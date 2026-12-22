"""Runs a playbook for an alert and decides. A configuration is the set of connected tools, playbooks and tuning rules."""

from .connectors import CONNECTORS
from .data import ALERTS, CLASSES

PLAYBOOKS = {
    "signin": [("siem", "signin_history"), ("siem", "vpn_egress"), ("idp", "mfa_events"), ("intel", "reputation"), ("tickets", "approved_change")],
    "powershell": [("edr", "process_tree"), ("edr", "memory_access"), ("edr", "outbound"), ("intel", "reputation"), ("tickets", "approved_change")],
    "accesskey": [("cloud", "key_calls"), ("cloud", "new_network"), ("intel", "reputation"), ("tickets", "approved_change")],
    "consent": [("cloud", "app_record"), ("cloud", "scopes"), ("mail", "inbox_rules"), ("intel", "reputation"), ("tickets", "approved_change")],
}

RESPONSES = {
    "signin": "Revoke sessions and reset the password",
    "powershell": "Isolate the host",
    "accesskey": "Disable the access key",
    "consent": "Revoke the app grant",
}

CHANGES = {
    "connect:idp": ("Connect the identity provider", "integration"),
    "connect:tickets": ("Connect change and travel tickets", "integration"),
    "connect:mail": ("Connect the mailbox audit log", "integration"),
    "playbook:consent": ("Add a playbook for OAuth consent grants", "new alert class"),
    "rule:ticket_closes": ("Close as benign whenever a ticket matches", "speed"),
    "rule:skip_memory": ("Skip the slow memory check on management tools", "speed"),
}

LIVE_DEFAULT = frozenset()
BASE_TOOLS = {"siem", "edr", "cloud", "intel"}
ESCALATE_AT, CLEAR_AT = 4, 0


def tools_of(config) -> set[str]:
    return BASE_TOOLS | {c.split(":")[1] for c in config if c.startswith("connect:")}


def investigate(alert: dict, config=LIVE_DEFAULT) -> dict:
    cls, config = alert["class"], set(config)
    result = {"id": alert["id"], "class": cls, "steps": [], "missing": [], "score": 0, "calls": 0, "seconds": 0.0, "response": None}
    if cls == "consent" and "playbook:consent" not in config:
        result.update(verdict="needs analyst", why=f"No playbook for “{CLASSES[cls]}”. Nothing was checked.")
        return result
    tools, closed_by_rule, strong = tools_of(config), False, False
    for tool, question in PLAYBOOKS[cls]:
        c = CONNECTORS[tool]
        if tool not in tools:
            result["missing"].append(c.name)
            result["steps"].append({"tool": c.name, "kind": c.kind, "question": question, "checked": False, "weight": 0, "finding": "Not connected, so not checked"})
            continue
        if question == "memory_access" and "rule:skip_memory" in config and alert["facts"].get("parent") in ("buildagent.exe", "ccmexec.exe"):
            result["steps"].append({"tool": c.name, "kind": c.kind, "question": question, "checked": False, "weight": 0, "finding": "Skipped by the speed rule"})
            continue
        weight, finding = c.ask(question, alert)
        if question == "approved_change" and weight < 0:
            closed_by_rule = "rule:ticket_closes" in config
            if strong:
                weight, finding = 0, finding + ". It does not explain the strong attack signal above"
        strong = strong or weight >= ESCALATE_AT
        result["steps"].append({"tool": c.name, "kind": c.kind, "question": question, "checked": True, "weight": weight, "finding": finding})
        result["score"] += weight
        result["calls"] += c.calls
        result["seconds"] += c.seconds
    score = result["score"]
    if closed_by_rule:
        result.update(verdict="benign", why="A ticket matched and the rule closes it regardless of other evidence.")
    elif score >= ESCALATE_AT:
        result.update(verdict="malicious", why=f"Evidence score {score} is at or above {ESCALATE_AT}.", response=RESPONSES[cls])
    elif score <= CLEAR_AT and not result["missing"]:
        result.update(verdict="benign", why=f"Evidence score {score} with every step checked.")
    elif score <= CLEAR_AT - 2:
        result.update(verdict="benign", why=f"Evidence score {score}: the activity is explained.")
    else:
        gap = f" Not checked: {', '.join(result['missing'])}." if result["missing"] else ""
        result.update(verdict="needs analyst", why=f"Evidence score {score} does not settle it.{gap}")
    return result


def grade(alert: dict, verdict: str) -> str:
    if verdict == alert["truth"]:
        return "correct"
    if verdict == "needs analyst":
        return "handed off"
    return "missed attack" if alert["truth"] == "malicious" else "false alarm"


def replay(config=LIVE_DEFAULT) -> dict:
    rows = []
    for a in ALERTS:
        r = investigate(a, config)
        rows.append({"id": a["id"], "class": a["class"], "title": a["title"], "subject": a["subject"], "entity": a["entity"],
                     "verdict": r["verdict"], "truth": a["truth"], "grade": grade(a, r["verdict"]), "calls": r["calls"], "seconds": r["seconds"],
                     "missing": r["missing"]})
    n = len(rows)
    totals = {g: sum(x["grade"] == g for x in rows) for g in ("correct", "handed off", "missed attack", "false alarm")}
    totals.update(alerts=n, calls=round(sum(x["calls"] for x in rows) / n, 1), seconds=round(sum(x["seconds"] for x in rows) / n, 1))
    return {"rows": rows, "totals": totals}


def compare(live, candidate) -> dict:
    a, b = replay(live), replay(candidate)
    diff = [{"id": y["id"], "title": y["title"], "note": next(al["note"] for al in ALERTS if al["id"] == y["id"]),
             "from": x["verdict"], "to": y["verdict"], "truth": y["truth"], "from_grade": x["grade"], "to_grade": y["grade"]}
            for x, y in zip(a["rows"], b["rows"], strict=True) if x["verdict"] != y["verdict"]]
    broken = [d for d in diff if d["from_grade"] == "correct" or d["to_grade"] == "missed attack"]
    reasons = [f"{d['id']} would go from {d['from']} to {d['to']}; the analyst answer is {d['truth']}." for d in broken]
    return {"live": a["totals"], "candidate": b["totals"], "changed": diff, "can_ship": not broken and bool(set(candidate) ^ set(live)),
            "blocked_because": reasons}


def weaknesses(live=LIVE_DEFAULT) -> list[dict]:
    """For each change not yet live, the alerts it alone would turn from wrong or handed off into correct."""
    base = {r["id"]: r["grade"] for r in replay(live)["rows"]}
    out = []
    for key, (label, kind) in CHANGES.items():
        if key in live:
            continue
        after = replay(set(live) | {key})["rows"]
        fixes = [r["id"] for r in after if r["grade"] == "correct" and base[r["id"]] != "correct"]
        breaks = [r["id"] for r in after if r["grade"] != "correct" and base[r["id"]] == "correct"]
        out.append({"key": key, "label": label, "kind": kind, "fixes": fixes, "breaks": breaks})
    return sorted(out, key=lambda w: (-len(w["fixes"]), len(w["breaks"])))
