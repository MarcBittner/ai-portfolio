"""The review gate for a proposed procedure. Code decides; a person signs off intended differences."""

import re

from .data import SAVED_SEARCHES, TODAY
from .search import procedure_text, run_legacy, run_new

DRAFTS = {
    "draft1": "Straight port of the old page",
    "draft2": "Tidied joins and date filter",
    "draft3": "Adds caller-chosen sorting",
    "draft4": "Port plus the contact date",
}
RULES = {
    "R1": "Never show a physician who asked not to be contacted",
    "R2": "No SQL text built from caller input",
    "R3": "Return the same physicians as the old page unless R1 explains the difference",
}


def blocked_on(record):
    if record["opt_out_flag"] == "Y":
        return "the old opt-out switch"
    if record["do_not_contact_on"] and str(record["do_not_contact_on"]) <= TODAY:
        return str(record["do_not_contact_on"])
    return None


def concatenated_params(sql):
    """Parameters pasted into a statement that the procedure then executes."""
    code = re.sub(r"--[^\n]*", "", sql)
    if not re.search(r"\bsp_executesql\b|\bEXEC(UTE)?\s*\(", code, re.IGNORECASE):
        return []
    outside = re.sub(r"N?'(?:[^']|'')*'", "''", code)
    return sorted(set(re.findall(r"\+\s*(@\w+)", outside) + re.findall(r"(@\w+)\s*\+", outside)))


def explain(record, search, side):
    """Why one physician is on only one of the two lists."""
    if side == "old only":
        since = blocked_on(record)
        if since:
            return "R1", f"Asked not to be contacted ({since}). The old page still shows them."
        state = search.get("state")
        if state and record["home_state"] == state and state not in record["licenses"]:
            return "R3", f"Lives in {state} with no {state} licence yet. The draft searches licences only."
        if search.get("available_by") and record["finish_year"] == search["available_by"]:
            return "R3", f"Finishes in {record['finish_year']}, the year asked for. The draft drops that year."
    return "R3", "No rule explains this difference."


def _records(db):
    records = {r["id"]: dict(r, licenses=set()) for r in db.execute("SELECT * FROM physician")}
    for row in db.execute("SELECT physician_id, state FROM state_license"):
        records[row["physician_id"]]["licenses"].add(row["state"])
    return records


def review(db, draft, signed_off=False):
    records = _records(db)
    searches, shown_blocked, unexplained, intended = [], set(), [], set()
    for search in SAVED_SEARCHES:
        old = [r["id"] for r in run_legacy(db, search)]
        new = [r["id"] for r in run_new(db, draft, search)]
        shown_blocked.update(i for i in new if blocked_on(records[i]))
        differences = []
        for side, ids in (("old only", sorted(set(old) - set(new))), ("new only", sorted(set(new) - set(old)))):
            for i in ids:
                rule, why = explain(records[i], search, side)
                (intended.add(i) if rule == "R1" else unexplained.append(i))
                differences.append({"id": i, "name": _name(records[i]), "side": side, "rule": rule, "why": why})
        searches.append({"name": search["name"], "old": len(old), "new": len(new), "differences": differences})

    pasted = concatenated_params(procedure_text(draft))
    findings = []
    if shown_blocked:
        names = ", ".join(_name(records[i]) for i in sorted(shown_blocked)[:3])
        findings.append({"rule": "R1", "text": f"{len(shown_blocked)} physicians who asked not to be contacted "
                                               f"would reach a recruiter, for example {names}."})
    if pasted:
        findings.append({"rule": "R2", "text": f"{', '.join(pasted)} is pasted into the SQL that runs. "
                                               "A caller can add their own statements."})
    if unexplained:
        findings.append({"rule": "R3", "text": f"{len(unexplained)} differences from the old page "
                                               "have no allowed reason."})
    if findings:
        status = "Blocked"
    elif intended and not signed_off:
        status = "Needs sign-off"
    else:
        status = "Ready to cut over"
    return {
        "draft": draft, "title": DRAFTS[draft], "status": status, "rules": RULES, "findings": findings,
        "searches": searches, "intended": len(intended), "procedure": procedure_text(draft),
        "note": note(draft, status, findings),
    }


def note(draft, status, findings):
    """The message an engineer pastes back to the coding agent."""
    if not findings:
        return f"{draft}.sql passes R1 to R3. Status: {status}."
    lines = [f"{draft}.sql is blocked. Fix these, keep the parameters as they are, and rerun the gate:"]
    lines += [f"- {f['rule']} ({RULES[f['rule']]}): {f['text']}" for f in findings]
    return "\n".join(lines)


def _name(record):
    return f"Dr. {record['first_name']} {record['last_name']} (#{record['id']})"
