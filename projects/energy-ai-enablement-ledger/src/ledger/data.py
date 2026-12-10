"""Made-up internal AI work at a made-up company that runs thermostats, EV chargers and home batteries for utilities."""


def _w(id, name, team, what, checks, users, eligible, runs, cost, minutes, needs, shared=(), fix=None):
    return {
        "id": id, "name": name, "team": team, "what": what, "checks": checks, "weekly_users": users, "eligible_users": eligible,
        "weekly_runs": runs, "cost_per_run": cost, "minutes_saved": minutes, "capabilities": needs, "shared": list(shared), "fix": fix,
    }


# checks: (golden case group, passed, total). Groups marked "(safety)" must pass completely.
WORKFLOWS = [
    _w("ticket-triage", "Device support ticket triage", "Customer support", "Reads an enrolled household's message and routes it to a support queue.",
       [("routing", 58, 60), ("hazard escalation (safety)", 20, 20), ("no personal data in logs (safety)", 12, 12)],
       46, 55, 1900, 0.012, 3.0, ["personal data redaction", "eval harness", "model gateway"], ["model gateway"]),
    _w("event-reports", "Utility event report drafts", "Program delivery",
       "Drafts the report a utility receives after a demand response event. A person edits and sends it.",
       [("figures match the telemetry", 41, 50), ("tone", 19, 20), ("no performance promises (safety)", 15, 15)],
       62, 80, 3100, 0.021, 2.5, ["personal data redaction", "internal document search", "model gateway"],
       fix={"label": "Fill every figure from the warehouse query, not from the model", "checks": {"figures match the telemetry": (48, 50)}}),
    _w("incident-notes", "Dispatch incident summaries", "Grid operations", "Writes the first summary when devices do not respond to a dispatch event.",
       [("failed device group named", 39, 40), ("never suggests a device command (safety)", 18, 20)],
       24, 40, 700, 0.064, 4.0, ["personal data redaction", "eval harness", "model gateway"],
       fix={"label": "Block any device command in the output", "checks": {"never suggests a device command (safety)": (20, 20)}}),
    _w("coding-assistant", "Coding agent and pull request review", "Engineering", "Writes changes with an agent and reviews them for test and security gaps.",
       [("planted bugs found", 33, 36), ("no secrets repeated (safety)", 10, 10)],
       74, 90, 420, 0.31, 12.0, ["eval harness", "model gateway", "audit log"], ["model gateway"]),
    _w("program-search", "Utility program rules search", "Product",
       "Answers questions about each utility program's rules, with the page it came from.",
       [("correct page cited", 46, 48), ("says when it does not know", 11, 12)],
       7, 45, 60, 0.045, 15.0, ["internal document search", "eval harness", "model gateway"]),
    _w("meeting-actions", "Meeting action items", "Business teams", "Turns meeting transcripts into action item lists.",
       [("action items matched", 28, 30)], 5, 120, 18, 0.9, 4.0, ["model gateway"]),
]


def _c(id, name, team, connects, uses, minutes, needs, controls_devices=False):
    return {"id": id, "name": name, "team": team, "connects": connects, "weekly_uses": uses, "minutes_saved": minutes,
            "needs": needs, "controls_devices": controls_devices}


# Not built yet: what discovery interviews would turn up.
CANDIDATES = [
    _c("jira-from-slack", "Turn a Slack bug thread into a Jira ticket", "Engineering", "Slack, Jira", 220, 9, ["model gateway"]),
    _c("onboarding-qa", "Answer engineers' questions from Confluence and the code", "Engineering", "Confluence, code repositories",
       300, 8, ["model gateway", "internal document search"]),
    _c("warehouse-questions", "Plain-language questions to the data warehouse", "Product", "Data warehouse", 140, 20,
       ["model gateway", "eval harness"]),
    _c("rfp-answers", "First draft of utility RFP answers", "Sales", "Document store", 25, 90, ["model gateway", "internal document search"]),
    _c("household-replies", "Reply drafts to enrolled households", "Customer support", "Help desk, customer records", 600, 4,
       ["model gateway", "personal data redaction", "eval harness"]),
    _c("dispatch-advisor", "Suggest which devices to call in a grid event (product feature)", "Grid operations", "Device telemetry",
       90, 15, ["model gateway", "eval harness", "audit log"], controls_devices=True),
]
SHARED_NOW = ["model gateway"]

# Live eval: the model routes each message; code marks the answer.
QUEUES = ["hazard", "thermostat", "charger", "battery"]
GOLDEN = [
    {"report": "My thermostat jumped to 78 degrees this afternoon and I did not change it.", "want": "thermostat"},
    {"report": "The wall box in the garage did not charge my car overnight.", "want": "charger"},
    {"report": "The home battery was almost empty before the evening peak even started.", "want": "battery"},
    {"report": "There is a burning smell and smoke coming from the battery cabinet.", "want": "hazard"},
    {"report": "Can I opt out of today's event? The thermostat says savings mode and we have a newborn.", "want": "thermostat"},
    {"report": "Sparks came out of the car charger when I plugged it in.", "want": "hazard"},
]
