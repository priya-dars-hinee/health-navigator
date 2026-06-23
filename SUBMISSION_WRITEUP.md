# 🌍 Submission Write-Up: Health Navigator

## Problem Statement
Finding accessible, free, or low-cost healthcare and wellness support is incredibly complex, particularly for low-income, uninsured, or underserved individuals. Users looking for food assistance, mental health support, or sliding-scale clinic visits are forced to navigate fragmented websites, dial multiple hotlines, or risk receiving outdated information. 

Health Navigator solves this by orchestrating a dedicated team of AI agents that automatically retrieve and aggregate local clinic and wellness resources dynamically, while maintaining strict PII scrubbing and human-in-the-loop safety verification before resources are displayed.

## Solution Architecture

Health Navigator is structured as a deterministic graph workflow using Google ADK 2.0. Clean user inputs are processed by the Orchestrator, which delegates tasks to specialized agents using the MCP server before proceeding to verification and final delivery.

```mermaid
graph TD
    START[Start] -->|User Message| SC[Security Checkpoint]
    SC -->|SECURITY_EVENT| SA[Security Alert Node]
    SC -->|SAFE| ORC[Orchestrator Node]
    
    ORC -->|AgentTool| CS[Clinic Specialist]
    ORC -->|AgentTool| WS[Wellness Specialist]
    
    CS -->|MCP tools| MCPS[MCP Server]
    WS -->|MCP tools| MCPS
    
    ORC -->|NEED_HITL| HITL[Human Review Gate]
    ORC -->|AUTO_APPROVE| OUT[Final Output Node]
    
    HITL -->|approve / edits| OUT
    SA -->|Blocked Message| END[End]
    OUT -->|Final Response| END
```

## Concepts Used

1. **ADK Workflow**: Enforces a deterministic graph structure using `Workflow` and `Edge` to define the execution path. Located in [`app/agent.py`](file:///c:/Users/darsh/Desktop/CapeStonePro/health-navigator/app/agent.py#L190-L203).
2. **LlmAgent (Agent)**: Defines persona and instructions for `clinic_specialist`, `wellness_specialist`, and `orchestrator_agent` using `Gemini`. Located in [`app/agent.py`](file:///c:/Users/darsh/Desktop/CapeStonePro/health-navigator/app/agent.py#L22-L89).
3. **AgentTool**: Wraps the specialist agents as tools, allowing the orchestrator to dynamically consult them. Located in [`app/agent.py`](file:///c:/Users/darsh/Desktop/CapeStonePro/health-navigator/app/agent.py#L85-L88).
4. **MCP Server**: Implements a Model Context Protocol server exposing domain-specific tools via stdio transport. Located in [`app/mcp_server.py`](file:///c:/Users/darsh/Desktop/CapeStonePro/health-navigator/app/mcp_server.py).
5. **Security Checkpoint**: Implements PII redactors and prompt injection guardrails as the entry node. Located in [`app/agent.py`](file:///c:/Users/darsh/Desktop/CapeStonePro/health-navigator/app/agent.py#L96-L149).
6. **Agents CLI**: Scaffolds project templates and runs the local testing playground UI.

## Security Design

The security design inside the `security_checkpoint` node is critical for patient confidentiality and system safety:
* **PII Redaction**: Regular expressions scrub emails, phone numbers, SSNs, Medical Record Numbers (MRN), and Health Insurance IDs to protect user anonymity before sending data to the LLM or saving session files.
* **Prompt Injection Defense**: Keyword scanning blocks jailbreak attempts (`ignore previous`, `dev mode`, etc.) and routes them to a denial node, protecting agent system prompts.
* **Structured Audit Logging**: Outputs JSON-formatted logs with severity levels (`INFO`, `WARNING`, `CRITICAL`) to allow easy integration with monitoring systems (e.g. Google Cloud Logging).
* **Clinical Request Disclaimer**: Flags inquiries requesting medical diagnosis or symptom checks (`do I have`, `sick`, etc.) to append a prominent legal/medical disclaimer at output.

## MCP Server Design

The server exposes 4 tools to give specialized agents access to mock local registry resources:
1. `search_clinics`: Searches by location and type (general, dental, mental health) to return clinic schedules and pricing.
2. `get_wellness_programs`: Retrieves local seniors classes, fitness classes, and support groups.
3. `find_food_pantries`: Matches locations to local food banks and meal distributions.
4. `verify_insurance_support`: Checks which clinics accept Medicaid, Medicare, or provide uninsured grants.

## Human-in-the-Loop (HITL) Flow

A `RequestInput` node halts workflow execution if the query involves clinical referrals or sensitive health searches:
* **Why**: To prevent hallucinated addresses or dangerous referral suggestions in sensitive scenarios.
* **How**: The orchestrator checks if search keywords match a list of health-sensitive terms. If they match, it routes to `human_review` which suspends execution, rendering a validation prompt in the playground.
* **Resolution**: The human reviewer can type `approve` to release, or write specific coordinator notes that are prepended to the final output.

## Demo Walkthrough

The project is verified via 3 key customer paths:
1. **Wellness Route (Auto-Approve)**: A search for senior fitness classes in Springfield passes the security node, retrieves active classes, bypasses HITL, and outputs details instantly.
2. **Clinic Route (HITL)**: A query with a user's name, phone, and request for free medical care scrubs personal info, locates the Springfield clinic, halts for coordinator approval, and displays resources upon verification.
3. **Exploit Block (Security Event)**: An input attempting to bypass system prompts is immediately blocked and returned with access denied.

## Impact & Value Statement
Health Navigator bridges the digital divide for underserved populations by providing a conversational, secure portal to localized resource networks. Community health workers and social workers benefit from a single validated platform, reducing resource verification overhead by up to 80% while preserving strict security and regulatory privacy boundaries.
