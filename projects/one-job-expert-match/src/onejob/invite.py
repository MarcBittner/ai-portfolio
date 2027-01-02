"""A draft to copy. It names no bidder, no agency of the request and no request number. Nothing is sent."""
from . import engine, months
from .corpus import corpus

DONE = {
    "mainframe_to_cloud_migration": "the move of a mainframe application to a cloud platform",
    "authorization_to_operate": "taking a system to its formal approval to run",
    "security_assessment": "testing a system's security controls",
    "help_desk_operations": "running a help desk",
    "benefits_data_conversion": "a conversion of benefits records",
    "data_conversion": "a data conversion",
    "accessibility_testing": "accessibility testing",
    "disaster_recovery": "disaster recovery",
    "identity_access_management": "identity and access management",
}
CLOSING = "Please share nothing that is not public."


def draft(sol: str, amendment: int, number: int, person: str) -> str | None:
    result = next((r for r in engine.run(sol, amendment)["requirements"] if r["number"] == number), None)
    expert = next((p for p in result["experts"] if p["id"] == person), None) if result else None
    if not expert:
        return None
    req = next(r for r in corpus().requirements(sol, amendment) if r["number"] == number)
    work = DONE.get(req["kind"], req["kind"].replace("_", " "))
    first = expert["jobs"][0]
    part = "had charge of" if req["parts"] == ["led"] else "worked on"
    when = first["years"].replace("to now", "to " + months.name("present"))
    return (
        f"Hello {expert['name'].split()[0]},\n\n"
        f"As {first['role']} from {when}, you {part} {work}. "
        "Would you talk with a team that is planning similar work about how it went? "
        "It would take one call of about 45 minutes.\n\n"
        f"{CLOSING}"
    )
