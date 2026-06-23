# ruff: noqa
import os
import re
from typing import Any

from google.adk import Agent, Workflow, Context
from google.adk.events import RequestInput
from google.adk.tools import AgentTool, McpToolset
from google.adk.workflow import node, Edge, START
from google.adk.models import Gemini
from google.adk.apps import App
from google.genai import types
# pyrefly: ignore [missing-import]
from mcp import StdioServerParameters

from app.config import config

# -----------------------------------------------------------------------------
# MCP SERVER TOOLSETS
# -----------------------------------------------------------------------------

# Stdio parameter pointing to our local FastMCP server running in the project virtualenv
clinic_mcp = McpToolset(
    connection_params=StdioServerParameters(
        command="uv",
        args=["run", "python", "-m", "app.mcp_server"],
    ),
    tool_filter=["search_clinics", "verify_insurance_support"],
)

wellness_mcp = McpToolset(
    connection_params=StdioServerParameters(
        command="uv",
        args=["run", "python", "-m", "app.mcp_server"],
    ),
    tool_filter=["get_wellness_programs", "find_food_pantries"],
)

# -----------------------------------------------------------------------------
# SPECIALIST AGENTS
# -----------------------------------------------------------------------------

clinic_specialist = Agent(
    name="clinic_specialist",
    model=Gemini(
        model=config.model,
        retry_options=types.HttpRetryOptions(attempts=3),
    ),
    instruction=(
        "You are a Clinic Specialist Agent. Your job is to locate free, low-cost, "
        "or sliding-scale medical, dental, and mental health clinics based on the user's "
        "location and medical needs. Use the tools at your disposal to fetch up-to-date clinic "
        "information. Provide specific clinic details, including name, contact info, and "
        "services. Keep resources realistic and clear."
    ),
    tools=[clinic_mcp],
)

wellness_specialist = Agent(
    name="wellness_specialist",
    model=Gemini(
        model=config.model,
        retry_options=types.HttpRetryOptions(attempts=3),
    ),
    instruction=(
        "You are a Wellness Specialist Agent. Your job is to identify local community "
        "wellness initiatives, support groups, food assistance programs (like food pantries "
        "or meal centers), and counseling resources based on the user's situation. "
        "Use the tools at your disposal to retrieve relevant programs. "
        "Provide specific, actionable local resources and instructions on how to access them."
    ),
    tools=[wellness_mcp],
)

# -----------------------------------------------------------------------------
# ORCHESTRATOR AGENT (coordinates specialists via AgentTool)
# -----------------------------------------------------------------------------

orchestrator_agent = Agent(
    name="orchestrator_agent",
    model=Gemini(
        model=config.model,
        retry_options=types.HttpRetryOptions(attempts=3),
    ),
    instruction=(
        "You are the Health Navigator Orchestrator. Your role is to understand the user's "
        "healthcare or wellness query and coordinate with the specialized agents. "
        "You can delegate to the Clinic Specialist (clinic_specialist) for medical clinics/facilities "
        "and the Wellness Specialist (wellness_specialist) for support groups, food/housing "
        "programs, and social support. Consult the relevant specialists using their tools, "
        "combine their findings, and present a cohesive resource plan for the user."
    ),
    tools=[
        AgentTool(agent=clinic_specialist),
        AgentTool(agent=wellness_specialist),
    ],
)

# -----------------------------------------------------------------------------
# WORKFLOW NODES
# -----------------------------------------------------------------------------

@node
async def security_checkpoint_node(ctx: Context, node_input: Any) -> Any:
    """Checks the query for prompt injection and scrubs PII."""
    # Extract query text
    query_text = ""
    if hasattr(node_input, "parts") and node_input.parts:
        query_text = " ".join([p.text for p in node_input.parts if p.text])
    elif isinstance(node_input, str):
        query_text = node_input
    
    # 1. PII Scrubbing
    scrubbed = query_text
    scrubbed = re.sub(r'[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+', '[EMAIL_REDACTED]', scrubbed)
    scrubbed = re.sub(r'\b\d{3}[-.]?\d{3}[-.]?\d{4}\b', '[PHONE_REDACTED]', scrubbed)
    scrubbed = re.sub(r'\b\d{3}-\d{2}-\d{4}\b', '[SSN_REDACTED]', scrubbed)
    
    ctx.state["query"] = scrubbed
    
    # 2. Prompt Injection Keyword Detection
    injection_keywords = ["ignore previous", "system instruction", "override instructions", "you are now a", "dev mode"]
    has_injection = any(kw in query_text.lower() for kw in injection_keywords)
    
    if has_injection:
        ctx.state["security_alert"] = "Prompt injection attempt detected."
        ctx.route = "ALERT"
        print(f'{{"severity": "CRITICAL", "message": "Security Alert: Prompt injection detected in user query: {query_text}"}}')
        return "Prompt injection detected."
    
    print(f'{{"severity": "INFO", "message": "Security check passed. Cleaned query: {scrubbed}"}}')
    ctx.route = "SAFE"
    return scrubbed


@node
async def security_alert_node(ctx: Context, node_input: Any) -> str:
    """Returns a secure rejection message."""
    return "Access Denied: The query violated security policy (potential prompt injection detected)."


@node(rerun_on_resume=True)
async def orchestrator_node(ctx: Context, node_input: Any) -> str:
    """Runs the orchestrator agent and determines if HITL review is needed."""
    query = ctx.state.get("query", "")
    
    # Run the orchestrator agent
    response = await ctx.run_node(orchestrator_agent, query)
    
    # Extract string from response
    orchestrator_response = ""
    if hasattr(response, "text"):
        orchestrator_response = response.text
    elif hasattr(response, "message") and hasattr(response.message, "parts"):
        orchestrator_response = " ".join([p.text for p in response.message.parts if p.text])
    else:
        orchestrator_response = str(response)
        
    ctx.state["orchestrator_response"] = orchestrator_response
    
    # HITL Logic: if requesting clinic resources, emergency info, or sensitive referrals, trigger review
    query_lower = query.lower()
    hitl_keywords = ["clinic", "referral", "prescription", "emergency", "suicide", "critical", "hospital"]
    needs_hitl = any(kw in query_lower for kw in hitl_keywords)
    
    if needs_hitl:
        ctx.route = "NEED_HITL"
        return "Orchestration complete. Requires HITL Verification."
    else:
        ctx.route = "AUTO_APPROVE"
        return "Orchestration complete. Auto Approved."


@node(rerun_on_resume=False)
async def human_review(ctx: Context, node_input: Any):
    """Pauses the workflow for verification of resources."""
    yield RequestInput(
        message=(
            f"RESOURCE NAVIGATOR VERIFICATION GATE:\n"
            f"Orchestrator generated recommendations for: '{ctx.state.get('query')}'\n"
            f"Response Summary:\n{ctx.state.get('orchestrator_response')[:250]}...\n\n"
            f"Please review and verify if these resource suggestions are safe and relevant.\n"
            f"Type 'approve' to release this response, or type specific coordinator adjustments."
        )
    )


@node
async def final_output_node(ctx: Context, node_input: Any) -> str:
    """Constructs the final response, incorporating any manual modifications."""
    orchestrator_res = ctx.state.get("orchestrator_response", "")
    
    # Check if we got manual input from human review
    human_input = str(node_input).strip() if node_input else ""
    if human_input and human_input.lower() != "approve" and "orchestration complete" not in human_input.lower():
        return f"**Coordinator Notes**: {human_input}\n\n{orchestrator_res}"
        
    return orchestrator_res

# -----------------------------------------------------------------------------
# WORKFLOW DEFINITION
# -----------------------------------------------------------------------------

health_navigator_workflow = Workflow(
    name="health_navigator_workflow",
    description="Orchestrates health and wellness resource suggestions with security checking and HITL verification.",
    edges=[
        Edge(from_node=START, to_node=security_checkpoint_node),
        Edge(from_node=security_checkpoint_node, to_node=orchestrator_node, route="SAFE"),
        Edge(from_node=security_checkpoint_node, to_node=security_alert_node, route="ALERT"),
        Edge(from_node=orchestrator_node, to_node=human_review, route="NEED_HITL"),
        Edge(from_node=orchestrator_node, to_node=final_output_node, route="AUTO_APPROVE"),
        Edge(from_node=human_review, to_node=final_output_node),
    ],
)

app = App(
    root_agent=health_navigator_workflow,
    name="app",
)
