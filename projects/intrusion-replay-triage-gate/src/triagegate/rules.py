"""Replay scoring, the release gate, response permissions and containment checks."""

from .agents import view

REVERSIBLE, APPROVAL, SIRT_ONLY = "reversible", "approval", "sirt_only"
SOURCES_FOR_AUTO = 2


def unsupported(case, answer):
    """A 'benign' that did not look at every needed source is a guess, even when it happens to be right."""
    return answer["verdict"] == "benign" and not set(case["needs"]) <= set(answer["sources_checked"])


def score(cases, answers):
    rows, total = [], {"caught": 0, "threats": 0, "missed": 0, "false_escalations": 0, "unsupported": 0}
    for case in cases:
        answer = answers[case["id"]]
        verdict, truth = answer["verdict"], case["truth"]
        if truth == "threat":
            total["threats"] += 1
            total["caught" if verdict == "threat" else "missed"] += 1
        elif verdict == "threat":
            total["false_escalations"] += 1
        guess = "sources_checked" in answer and unsupported(case, answer)
        total["unsupported"] += guess
        rows.append({"id": case["id"], "title": case["title"], "truth": truth, "agent": verdict,
                     "analyst": case["analyst"], "correct": verdict == truth, "unsupported": guess})
    return {"rows": rows, "total": total}


def replay(cases, agent):
    return score(cases, {c["id"]: agent(view(c)) for c in cases})


def baseline(cases):
    return score(cases, {c["id"]: {"verdict": c["analyst"]} for c in cases})["total"]


def gate(agent_total, analyst_total):
    reasons = []
    if agent_total["missed"] > analyst_total["missed"]:
        reasons.append(f"Misses {agent_total['missed']} intrusions; "
                       f"the analyst baseline misses {analyst_total['missed']}.")
    if agent_total["false_escalations"] > analyst_total["false_escalations"]:
        reasons.append(f"Raises {agent_total['false_escalations']} false alarms; the analyst baseline raises "
                       f"{analyst_total['false_escalations']}. It would contain healthy systems.")
    if agent_total["unsupported"]:
        reasons.append(f"Closes {agent_total['unsupported']} findings without checking every needed source.")
    return reasons


def may_auto_run(action, answer, case, trusted):
    cited_sources = {e["source"] for e in case["events"] if e["id"] in answer["cited"]}
    return (trusted and action["tier"] == REVERSIBLE and answer["verdict"] == "threat"
            and len(cited_sources) >= SOURCES_FOR_AUTO)


def verify(case, done):
    closed = {p for a in case["actions"] if a["id"] in done for p in a["closes"]}
    still = [label for key, label in case["paths"] if key not in closed]
    return {"contained": not still,
            "checks": [{"path": label, "open": key not in closed,
                        "evidence": "still in use after the action" if key not in closed
                        else "no activity since it was closed"} for key, label in case["paths"]],
            "still_open": still}


def roadmap(cases, replayed):
    answers = {r["id"]: r["agent"] for r in replayed["rows"]}
    rows = []
    for case in cases:
        if case["truth"] == "benign":
            continue
        if case["missing"]:
            status, work = "blind", "Collect {}".format(", ".join(case["missing"]))
        elif answers[case["id"]] != "threat":
            status, work = "missed", "Add a volume-over-time detection and replay it"
        else:
            status, work = "covered", "Keep in the regression set"
        likelihood, impact = case["risk"]
        rows.append({"area": case["area"], "technique": case["technique"], "status": status, "next": work,
                     "likelihood": likelihood, "impact": impact, "priority": likelihood * impact})
    return sorted(rows, key=lambda r: (r["status"] == "covered", -r["priority"]))
