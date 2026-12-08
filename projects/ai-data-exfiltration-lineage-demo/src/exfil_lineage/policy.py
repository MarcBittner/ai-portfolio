"""Policy matrix: highest label level x destination class -> allow / warn / block."""

DEST_CLASSES = {
    "sanctioned_ai": "Company-approved AI tenant",
    "unsanctioned_ai": "Consumer or unvetted AI web app",
    "ai_extension": "AI browser extension",
    "mcp_external": "Agent tool call that leaves the company",
    "mcp_internal": "Agent tool call inside the company",
    "internal": "Internal application",
}
OUTBOUND = {"unsanctioned_ai", "ai_extension", "mcp_external"}
STEPS = ["allow", "warn", "block"]


def decide(level: int, dest_class: str) -> str:
    if level == 0:
        return "allow"
    if dest_class in OUTBOUND:
        return "block" if level >= 3 else "warn"
    if level >= 4:
        return "warn"
    return "allow"


def escalate(decision: str, user_risk: str) -> str:
    if user_risk == "elevated" and decision == "warn":
        return "block"
    return decision


def matrix() -> list[dict]:
    rows = []
    for cls, name in DEST_CLASSES.items():
        rows.append(
            {
                "class": cls,
                "name": name,
                "medium": decide(2, cls),
                "high": decide(3, cls),
                "critical": decide(4, cls),
            }
        )
    return rows
