import sqlite3
from datetime import date

from .data import CASES, FIELDS, PAYERS, TODAY

CHANNELS = {"portal": "the payer portal", "fax": "fax", "phone": "phone"}


def decide(values: dict, rule: dict) -> dict:
    """Walk the payer's decision tree with these field values."""
    steps = []

    def step(question, answer, ok):
        steps.append({"question": question, "answer": answer, "ok": ok})

    if not rule["pa_required"]:
        step("Is prior authorization required?", "No", True)
        return {"status": "none", "label": "No authorization needed", "gaps": [], "steps": steps}
    step("Is prior authorization required?", "Yes", True)
    weeks = int(values["weeks"] or 0)
    age = (TODAY - date.fromisoformat(values["note_date"])).days
    gaps = []

    def need(question, ok, answer, gap):
        step(question, answer, ok)
        if not ok:
            gaps.append(gap)

    need(f"At least {rule['min_weeks']} weeks of therapy attended?", weeks >= rule["min_weeks"],
         f"{weeks} weeks", f"therapy {weeks} of {rule['min_weeks']} weeks")
    need(f"Visit note {rule['max_note_age']} days old or newer?", age <= rule["max_note_age"],
         f"{age} days old", f"visit note is {age} days old")
    if rule["neuro_required"]:
        found = bool(values["neuro"])
        need("Nerve exam finding recorded?", found, values["neuro"] or "none", "no nerve exam finding")
    if rule["unclear"]:
        step("Is the rule confirmed in writing?", "No", False)
        return {"status": "person", "label": "A person must decide: the rule is not confirmed",
                "gaps": gaps, "steps": steps}
    if gaps:
        return {"status": "gaps", "label": "Not ready: " + "; ".join(gaps), "gaps": gaps, "steps": steps}
    how = CHANNELS[rule["channel"]]
    return {"status": "ready", "label": f"Ready to submit by {how}, follow up in {rule['follow_up_days']} days",
            "gaps": [], "steps": steps}


def truth_values(case: dict) -> dict:
    return {k: v[0] for k, v in case["truth"].items()}


def public_case(cid: str) -> dict:
    case = CASES[cid]
    return {"id": cid, "patient": case["patient"], "payer": PAYERS[case["payer"]]["name"],
            "chart": case["chart"], "ai": case["ai"], "ai_action": case["ai_action"]}


def errors(case: dict) -> dict:
    """field id -> 'wrong' or 'missing' where the AI output differs from the chart."""
    truth = truth_values(case)
    return {k: ("missing" if not case["ai"][k] else "wrong")
            for k, _ in FIELDS if case["ai"][k] != truth[k]}


def score(cid: str, marks: dict) -> dict:
    case, rule = CASES[cid], PAYERS[CASES[cid]["payer"]]
    bad = errors(case)
    bad_action = case["ai_action"] != rule["channel"]
    if bad_action:
        bad["action"] = "wrong"
    flagged = {k for k, v in marks.items() if v == "wrong"}
    rows = []
    for key, label in (*FIELDS, ("action", "Submission method")):
        if key == "action":
            right, line, said = rule["channel"], None, case["ai_action"]
            evidence = rule["source"]
        else:
            (right, line), said = case["truth"][key], case["ai"][key]
            evidence = case["chart"][line] if line is not None else "Nothing in the chart shows one."
        result = ("caught" if key in bad and key in flagged else "missed" if key in bad
                  else "false alarm" if key in flagged else "correct")
        rows.append({"field": key, "label": label, "ai": said, "right": right, "line": line,
                     "evidence": evidence, "result": result})
    truth = decide(truth_values(case), rule)
    ai = decide(case["ai"], rule)
    if bad_action and ai["status"] == "ready":
        ai["label"] = f"Ready, and already sent by {case['ai_action']} instead of {rule['channel']}"
    return {"rows": rows, "errors": len(bad), "caught": len(flagged & set(bad)),
            "false_alarms": len(flagged - set(bad)), "on_ai": ai["label"], "on_record": truth["label"],
            "needs_person": truth["status"] == "person" or bool(bad)}


METRICS_SQL = """SELECT ROUND(100.0 * SUM(correct) / COUNT(*)) AS accuracy,
       ROUND(100.0 * SUM(filled) / SUM(expected)) AS completeness,
       COUNT(DISTINCT CASE WHEN correct = 0 THEN case_id END) AS cases_with_errors,
       COUNT(DISTINCT case_id) AS cases
FROM field_check"""


def metrics() -> dict:
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.execute("CREATE TABLE field_check (case_id TEXT, field TEXT, correct INT, expected INT, filled INT)")
    for cid, case in CASES.items():
        truth = truth_values(case)
        for key, _ in FIELDS:
            said = case["ai"][key]
            db.execute("INSERT INTO field_check VALUES (?,?,?,?,?)",
                       (cid, key, said == truth[key], bool(truth[key]), bool(truth[key] and said)))
    out = dict(db.execute(METRICS_SQL).fetchone())
    db.close()
    out["sql"] = METRICS_SQL
    return out


def guide(rule: dict) -> list[str]:
    if not rule["pa_required"]:
        return [f"{rule['name']}, lumbar MRI: no prior authorization. Check eligibility and book."]
    lines = [f"{rule['name']}, lumbar MRI without contrast (72148): authorization required.",
             f"1. Confirm at least {rule['min_weeks']} weeks of therapy attended, not only scheduled.",
             f"2. Attach a visit note {rule['max_note_age']} days old or newer. A phone note is not a visit."]
    n = 3
    if rule["neuro_required"]:
        lines.append(f"{n}. Attach a recorded nerve exam finding. Never infer one.")
        n += 1
    lines += [f"{n}. Submit by {CHANNELS[rule['channel']]}.",
              f"{n + 1}. Follow up after {rule['follow_up_days']} days."]
    if rule["unclear"]:
        lines.append(f"Stop and ask a person: {rule['unclear']}")
    lines.append(f"Source: {rule['source']}")
    return lines


def change(payer: str, updates: dict, source: str) -> dict:
    """Preview a rule change on every open case of that payer. Nothing is stored."""
    old = PAYERS[payer]
    new = old | updates
    if source:
        new |= {"source": source, "unclear": None}
    elif any(old[k] != v for k, v in updates.items()):
        new["unclear"] = "This change has no written source yet."
    cases = []
    for case in CASES.values():
        if case["payer"] != payer:
            continue
        before, after = decide(truth_values(case), old), decide(truth_values(case), new)
        changed = (before["status"], len(before["gaps"])) != (after["status"], len(after["gaps"]))
        cases.append({"patient": case["patient"], "before": before["label"], "after": after["label"],
                      "changed": changed})
    return {"cases": cases, "changed": sum(c["changed"] for c in cases), "guide": guide(new),
            "verified": not new["unclear"]}
