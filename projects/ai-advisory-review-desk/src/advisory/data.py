"""Made-up clients. No real firm, person or figure."""

CONTROLS = {
    "policy": "Client AI policy sign-off",
    "dlp": "Data protection labels and DLP",
    "logging": "Activity logging",
    "identity": "Own agent identity",
    "approval": "Person approves each action",
}


def _live(i, name, platform, sources, sensitivity, seats, seat_price, est, active, hours, controls, credits=0, budget=0, acts=False):
    return {"id": i, "name": name, "platform": platform, "sources": sources, "sensitivity": sensitivity, "acts": acts, "status": "live",
            "seats": seats, "seat_price": seat_price, "est_hours": est, "active": active, "hours": hours, "credits": credits,
            "credit_budget": budget, "controls": controls}


def _next(i, name, platform, sources, sensitivity, est, cost, readiness, complexity, days, controls, acts=False):
    return {"id": i, "name": name, "platform": platform, "sources": sources, "sensitivity": sensitivity, "acts": acts, "status": "backlog",
            "est_hours": est, "monthly_cost": cost, "readiness": readiness, "complexity": complexity, "days": days, "controls": controls}


ALL = list(CONTROLS)
CREDIT_PRICE = 0.01

CLIENTS = {
    "pe": {"name": "Private equity firm (made up)", "rate": 95, "days": 20, "cases": [
        _live("deal-summaries", "Deal room summaries", "Claude", "SharePoint deal rooms", "confidential", 40, 30, 120, 34, 138, ["policy", "dlp", "logging"]),
        _live("meeting-notes", "Meeting notes and actions", "Microsoft 365 Copilot", "Teams, Outlook", "internal", 80, 30, 160, 31, 92, ["policy"]),
        _live("lp-drafts", "Investor letter first drafts", "ChatGPT Enterprise", "Uploaded quarterly packs", "confidential", 15, 60, 45, 3, 9, ["policy", "dlp"]),
        _next("portfolio-qa", "Portfolio company questions (RAG)", "Azure AI Foundry", "Board packs, KPI files", "confidential", 90, 420, 4, 3, 8, ["policy", "dlp"]),
        _next("crm-update", "CRM updates from call notes", "Copilot Studio", "CRM through a custom connector", "confidential", 70, 180, 5, 2, 5, ["policy", "dlp", "logging"], acts=True),
        _next("policy-search", "Compliance policy search", "Gemini", "Policy library", "internal", 30, 90, 5, 1, 3, ["policy"]),
    ]},
    "wm": {"name": "Wealth manager (made up)", "rate": 80, "days": 15, "cases": [
        _live("client-prep", "Client meeting preparation", "Microsoft 365 Copilot", "CRM, Outlook, SharePoint", "regulated", 60, 30, 180, 52, 205, ["policy", "dlp", "logging"]),
        _live("kyc-intake", "Onboarding document intake", "Copilot Studio", "Uploaded identity and account forms", "regulated", 10, 30, 100, 8, 74, ["policy", "dlp", "logging", "identity"], 26000, 20000, True),
        _live("research-digest", "Research digest", "Gemini", "Licensed research feeds", "internal", 25, 30, 60, 5, 14, ["policy"]),
        _next("complaint-triage", "Complaint triage", "Claude", "Service mailbox", "regulated", 55, 160, 3, 2, 6, ["policy", "dlp", "logging"], acts=True),
        _next("adviser-playbook", "Shared prompt library for advisers", "Microsoft 365 Copilot", "SharePoint", "internal", 40, 0, 5, 1, 2, ["policy"]),
    ]},
    "ls": {"name": "Life sciences company (made up)", "rate": 70, "days": 25, "cases": [
        _live("sop-answers", "Procedure questions (RAG)", "Azure AI Foundry", "Controlled SOP library", "regulated", 120, 4, 150, 101, 171, ["policy", "dlp", "logging"], 9000, 15000),
        _live("grant-drafts", "Proposal drafting", "ChatGPT Enterprise", "Past proposals", "confidential", 30, 60, 90, 11, 41, ["policy"]),
        _next("deviation-drafts", "Deviation report drafts", "Claude", "Quality system export through MCP", "regulated", 110, 300, 3, 4, 14, ["policy"], acts=True),
        _next("lit-screen", "Literature screening", "Gemini", "Public abstracts", "internal", 65, 120, 4, 2, 6, ["policy"]),
        _next("vendor-review", "Vendor questionnaire answers", "Copilot Studio", "SharePoint evidence folder", "confidential", 35, 90, 4, 2, 5, ["policy", "dlp", "logging"]),
    ]},
}


def sample_csv(client: str) -> str:
    rows = [f"{c['id']},{c['active']},{c['hours']},{c['credits']}" for c in CLIENTS[client]["cases"] if c["status"] == "live"]
    return "use_case,active_users,hours_saved,credits\n" + "\n".join(rows) + "\n"
