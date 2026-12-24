"""Feasibility rules and the handover note. No model decides a verdict."""

FITS, CONDITIONS, SPECIALIST = "Feasible", "Feasible with conditions", "Hand to a specialist"


def checks(c: dict) -> list[dict]:
    out = []

    def add(area: str, level: str, text: str, specialist: str = ""):
        out.append({"area": area, "level": level, "text": text, "specialist": specialist})

    if c["system"] == "Business Central":
        add("Integration", "ok", "Business Central has REST APIs for these records. Use a service identity with "
            "only the permission sets the job needs.")
    elif c["system"] == "SharePoint":
        add("Integration", "condition", "Index SharePoint through a connector and keep each file's permissions, "
            "so nobody is answered from a file they cannot open.")
    else:
        add("Integration", "condition", "An on-premises system needs a data gateway and an agreed API. Confirm one "
            "exists before promising dates.", "Integration architect")
    if c["data"] in ("personal", "financial"):
        add("Security", "condition", f"{c['data'].title()} data: sign in with Entra ID, use managed identities, "
            "keep keys in Key Vault and close public network access to the data services.")
    else:
        add("Security", "ok", "Internal data: Entra ID sign-in and role based access are enough to start.")
    if c["residency"] == "EU":
        add("Data residency", "condition", "Pick an EU region and an EU data zone or regional model deployment, "
            "not a global one.")
    if c["writes"] == "posts":
        add("Responsible AI", "stop", "The agent would change financial records with no person checking. Do not "
            "promise this. Offer drafts that a person approves, and get a specialist to review controls and audit.",
            "Responsible AI and finance controls specialist")
    elif c["writes"] == "drafts":
        add("Responsible AI", "condition", "Keep a person approving each record, and log what the model read and "
            "what was changed before posting.")
    elif c["audience"] == "customers":
        add("Responsible AI", "condition", "Tell visitors they are talking to AI, filter content, and give a way "
            "to reach a person.")
    else:
        add("Responsible AI", "ok", "Show the source of each answer and let people report a wrong one.")
    if c["users"] > 500:
        add("Capacity", "condition", "Test peak load against the model quota in the chosen region before go-live.",
            "Azure capacity specialist")
    return out


def verdict(found: list[dict]) -> str:
    levels = {f["level"] for f in found}
    return SPECIALIST if "stop" in levels else CONDITIONS if "condition" in levels else FITS


def handover(c: dict, found: list[dict]) -> str:
    who = [f for f in found if f["specialist"]]
    if not who:
        return ""
    lines = [f"Handover: {c['title']}", f"Partner question: {c['ask']}",
             f"Known: {c['users']} users, {c['system']}, {c['data']} data, {c['residency']} residency.",
             "Bring in:"]
    lines += [f"- {f['specialist']}: {f['text']}" for f in who]
    lines += ["To confirm with the partner before the call:", "- Which Azure and Microsoft 365 licences exist today?",
              "- Who signs off the result, and who can stop the agent?",
              "- What happens today when a record is wrong?"]
    return "\n".join(lines)
