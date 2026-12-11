"""Squad intake against quarterly capacity. Estimates are planning assumptions."""
from adoptdesk import read

WEEKS = 13
# half of each engineer's time goes to on-call, tactical work and leave
ROADMAP_SHARE = 0.5

# text, effort in engineer-weeks, teams helped, risk 0-3
REQUESTS = [
    ("Build a self-service module so teams can create a database without a ticket", 8, 5, 1),
    ("A long-lived cloud key is exposed in the commerce pipeline; rotate and remove it", 2, 1, 3),
    ("How do I get access to the staging cluster logs?", 0.5, 1, 0),
    ("Migrate the old cluster autoscaler to the new module on every cluster", 10, 6, 2),
    ("Our app has an application bug in the export button", 1, 1, 0),
    ("Build a cost dashboard per team so spend has an owner", 5, 6, 1),
    ("Automate node image patching across all three clouds", 9, 6, 3),
    ("Why does my pod keep getting evicted? Please help", 1, 1, 0),
    ("Template for new service repositories with delivery and alerts wired in", 7, 4, 1),
]


def triage(engineers: int, use_model: bool, visitor: str = "") -> dict:
    labels = read.label([r[0] for r in REQUESTS], read.ASK_LABELS, use_model, visitor)
    capacity = engineers * WEEKS * ROADMAP_SHARE
    items = []
    for (text, weeks, teams, risk), lab in zip(REQUESTS, labels["rows"], strict=True):
        if lab["disagree"]:
            # a wrong model label must not route work away from the squad on its own
            lab = {**lab, "chosen": lab["keyword"]}
        items.append({"text": text, "weeks": weeks, "teams": teams, "risk": risk, **lab,
                      "score": round((teams + 3 * risk) / weeks, 2)})
    used = 0.0
    for it in sorted(items, key=lambda i: (i["chosen"] != "security", -i["score"])):
        if it["chosen"] == "support":
            it["decision"] = "on-call rotation"
        elif it["chosen"] == "not-ours":
            it["decision"] = "send back to the owning team"
        elif used + it["weeks"] <= capacity:
            used += it["weeks"]
            it["decision"] = "this quarter"
        else:
            it["decision"] = "defer: does not fit"
    return {"items": items, "capacity": capacity, "used": used, "model": labels["model"]}
