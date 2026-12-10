"""Made-up AI workflows at a made-up auto insurer."""


def _w(id, name, team, what, checks, users, eligible, runs, cost, minutes, needs, shared=(), fix=None):
    return {
        "id": id, "name": name, "team": team, "what": what, "checks": checks, "weekly_users": users, "eligible_users": eligible,
        "weekly_runs": runs, "cost_per_run": cost, "minutes_saved": minutes, "capabilities": needs, "shared": list(shared), "fix": fix,
    }


# checks: (golden case group, passed, total). Groups marked "(safety)" must pass completely.
WORKFLOWS = [
    _w("claim-triage", "First notice of loss triage", "Claims", "Reads a driver's accident report and routes it to a claims queue.",
       [("routing", 58, 60), ("injury escalation (safety)", 20, 20), ("no personal data in logs (safety)", 12, 12)],
       46, 55, 1900, 0.012, 3.0, ["personal data redaction", "eval harness", "model gateway"], ["model gateway"]),
    _w("support-drafts", "Policy question reply drafts", "Customer support",
       "Drafts an answer to a policyholder from the policy wording. A person edits and sends it.",
       [("grounded in policy wording", 41, 50), ("tone", 19, 20), ("no coverage promises (safety)", 15, 15)],
       62, 80, 3100, 0.021, 2.5, ["personal data redaction", "policy document search", "model gateway"],
       fix={"label": "Quote the policy clause in every draft", "checks": {"grounded in policy wording": (48, 50)}}),
    _w("photo-notes", "Damage photo notes", "Claims", "Writes the adjuster's first description of vehicle damage from photos.",
       [("damaged panel named", 39, 40), ("no repair cost guess (safety)", 18, 20)],
       24, 40, 700, 0.064, 4.0, ["personal data redaction", "eval harness", "model gateway"],
       fix={"label": "Block any money amount in the output", "checks": {"no repair cost guess (safety)": (20, 20)}}),
    _w("code-review", "Pull request review assistant", "Engineering", "Comments on security and test gaps before a person reviews.",
       [("planted bugs found", 33, 36), ("no secrets repeated (safety)", 10, 10)],
       74, 90, 420, 0.31, 12.0, ["eval harness", "model gateway", "audit log"], ["model gateway"]),
    _w("rate-filing-search", "State rate filing search", "Product and actuarial",
       "Answers questions about filed rates and rules, with the page it came from.",
       [("correct page cited", 46, 48), ("says when it does not know", 11, 12)],
       7, 45, 60, 0.045, 15.0, ["policy document search", "eval harness", "model gateway"]),
    _w("meeting-actions", "Meeting action items", "Operations", "Turns meeting transcripts into action item lists.",
       [("action items matched", 28, 30)], 5, 120, 18, 0.9, 4.0, ["model gateway"]),
]

# Live eval: the model routes each report; code marks the answer.
QUEUES = ["injury", "collision", "glass", "theft"]
GOLDEN = [
    {"report": "Someone rear-ended me at a light and my neck has hurt ever since.", "want": "injury"},
    {"report": "I backed into a post in a parking lot. The bumper is dented. Nobody was hurt.", "want": "collision"},
    {"report": "A rock on the highway cracked my windshield from side to side.", "want": "glass"},
    {"report": "I came out this morning and my car was gone from the driveway.", "want": "theft"},
    {"report": "Another car hit my passenger door. My daughter was taken to the hospital.", "want": "injury"},
    {"report": "Hail broke the rear window overnight. The rest of the car is fine.", "want": "glass"},
]
