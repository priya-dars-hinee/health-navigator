import logging
# pyrefly: ignore [missing-import]
from mcp.server.fastmcp import FastMCP

# Initialize FastMCP Server
mcp = FastMCP("health-navigator-mcp")
logger = logging.getLogger("mcp_server")

# Mock database of clinics and programs
CLINICS_DB = [
    {
        "name": "Community Health Alliance Clinic",
        "location": "springfield",
        "category": "general",
        "phone": "555-0192",
        "address": "123 Main St, Springfield",
        "services": "Primary care, immunizations, basic lab work",
        "pricing": "Sliding scale based on income, free for uninsured",
        "insurance": "Medicaid, Medicare, Uninsured"
    },
    {
        "name": "Springfield Dental Aid",
        "location": "springfield",
        "category": "dental",
        "phone": "555-0144",
        "address": "456 Oak Ave, Springfield",
        "services": "Cleanings, fillings, emergency extractions",
        "pricing": "Free for children, low-cost co-pay for adults",
        "insurance": "Medicaid, Uninsured"
    },
    {
        "name": "Hope Mental Health Center",
        "location": "springfield",
        "category": "mental health",
        "phone": "555-0155",
        "address": "789 Pine Rd, Springfield",
        "services": "Individual counseling, support groups, crisis intervention",
        "pricing": "Sliding scale, grant-funded options available",
        "insurance": "Medicaid, Medicare, Private, Uninsured"
    },
    {
        "name": "Metro Family Clinic",
        "location": "metropolis",
        "category": "general",
        "phone": "555-9001",
        "address": "100 Science Plaza, Metropolis",
        "services": "Family medicine, pediatrics, prenatal care",
        "pricing": "Free for families below poverty line",
        "insurance": "Medicaid, Medicare, Uninsured"
    },
    {
        "name": "Metropolis Dental Outreach",
        "location": "metropolis",
        "category": "dental",
        "phone": "555-9002",
        "address": "200 Science Plaza, Metropolis",
        "services": "Preventative dental and restorative work",
        "pricing": "Co-pay matching income tier",
        "insurance": "Medicaid, Uninsured"
    }
]

WELLNESS_DB = [
    {
        "name": "Springfield Active Seniors Class",
        "location": "springfield",
        "type": "fitness",
        "description": "Low-impact aerobics and strength training for adults 60+.",
        "schedule": "Tuesdays & Thursdays 9:00 AM",
        "cost": "Free"
    },
    {
        "name": "Mindful Living Support Group",
        "location": "springfield",
        "type": "mental health",
        "description": "Weekly peer-led group focusing on stress management and mindfulness.",
        "schedule": "Mondays 7:00 PM",
        "cost": "Free (donation-based)"
    },
    {
        "name": "New Beginnings Food Pantry",
        "location": "springfield",
        "type": "food",
        "description": "Weekly grocery distribution for families in need.",
        "schedule": "Wednesdays 1:00 PM - 4:00 PM",
        "cost": "Free"
    },
    {
        "name": "Metropolis Community Kitchen",
        "location": "metropolis",
        "type": "food",
        "description": "Hot nutritious dinners served daily to anyone in need.",
        "schedule": "Daily 5:00 PM - 6:30 PM",
        "cost": "Free"
    }
]


@mcp.tool()
def search_clinics(location: str, category: str = "general") -> str:
    """Search for free or low-cost medical clinics in the specified location.

    Args:
        location: City, state, or ZIP code (e.g. 'springfield', 'metropolis').
        category: Category of clinic ('general', 'dental', 'mental health').
    """
    loc_clean = location.strip().lower()
    cat_clean = category.strip().lower()
    
    results = [
        c for c in CLINICS_DB 
        if loc_clean in c["location"] and (cat_clean == "all" or cat_clean in c["category"])
    ]
    
    if not results:
        return f"No free/low-cost clinics found in '{location}' under category '{category}'."
        
    out = [f"Found {len(results)} clinic(s) in {location}:"]
    for c in results:
        out.append(
            f"- **{c['name']}**\n"
            f"  Address: {c['address']}\n"
            f"  Phone: {c['phone']}\n"
            f"  Services: {c['services']}\n"
            f"  Pricing: {c['pricing']}\n"
            f"  Accepted Coverage: {c['insurance']}\n"
        )
    return "\n".join(out)


@mcp.tool()
def get_wellness_programs(location: str, program_type: str = "all") -> str:
    """Retrieve community wellness programs, fitness classes, and support resources in a location.

    Args:
        location: City, state, or ZIP code (e.g. 'springfield').
        program_type: Type of program ('fitness', 'mental health', 'food', 'all').
    """
    loc_clean = location.strip().lower()
    type_clean = program_type.strip().lower()
    
    results = [
        w for w in WELLNESS_DB
        if loc_clean in w["location"] and (type_clean == "all" or type_clean == w["type"])
    ]
    
    if not results:
        return f"No wellness programs or community resources found in '{location}' under type '{program_type}'."
        
    out = [f"Found {len(results)} community program(s) in {location}:"]
    for w in results:
        out.append(
            f"- **{w['name']}** ({w['type'].title()})\n"
            f"  Description: {w['description']}\n"
            f"  Schedule: {w['schedule']}\n"
            f"  Cost: {w['cost']}\n"
        )
    return "\n".join(out)


@mcp.tool()
def find_food_pantries(location: str) -> str:
    """Locate local food pantries and emergency food assistance resources.

    Args:
        location: City, state, or ZIP code.
    """
    loc_clean = location.strip().lower()
    results = [
        w for w in WELLNESS_DB
        if loc_clean in w["location"] and w["type"] == "food"
    ]
    
    if not results:
        return f"No food pantries found in '{location}'."
        
    out = [f"Food assistance options in {location}:"]
    for w in results:
        out.append(
            f"- **{w['name']}**\n"
            f"  Details: {w['description']}\n"
            f"  Hours: {w['schedule']}\n"
            f"  Cost: {w['cost']}\n"
        )
    return "\n".join(out)


@mcp.tool()
def verify_insurance_support(clinic_name: str) -> str:
    """Check what insurance or payment types a clinic accepts based on its name.

    Args:
        clinic_name: Exact or partial name of the clinic.
    """
    name_clean = clinic_name.strip().lower()
    results = [c for c in CLINICS_DB if name_clean in c["name"].lower()]
    
    if not results:
        return f"No coverage details found for clinic matching '{clinic_name}'."
        
    out = []
    for c in results:
        out.append(
            f"Clinic: **{c['name']}**\n"
            f"Coverage Supported: {c['insurance']}\n"
            f"Pricing Structure: {c['pricing']}\n"
        )
    return "\n".join(out)


if __name__ == "__main__":
    # Start stdio transport server
    mcp.run(transport="stdio")
