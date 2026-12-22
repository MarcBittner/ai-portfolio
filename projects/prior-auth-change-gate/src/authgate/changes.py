import difflib
import inspect
import logging

from . import cases, logic

TIERS = {"verify": "Always verify", "review": "Review closely", "trust": "Trust with a light review"}

CHANGES = [
    {
        "id": "PA-412",
        "title": "Simplify the six-week therapy rule",
        "kind": "auth",
        "old": logic.decide_current,
        "new": logic.decide_boundary,
        "touches": ["decision"],
    },
    {
        "id": "PA-415",
        "title": "Add a fast lane for urgent requests",
        "kind": "auth",
        "old": logic.decide_current,
        "new": logic.decide_urgent,
        "touches": ["decision"],
    },
    {
        "id": "RA-198",
        "title": "Cache the diagnosis code lookup",
        "kind": "codes",
        "old": logic.map_current,
        "new": logic.map_cached,
        "touches": ["codes"],
    },
    {
        "id": "PA-420",
        "title": "Log the full request to help debugging",
        "kind": "log",
        "old": logic.receive_current,
        "new": logic.receive_debug,
        "touches": ["member data"],
    },
    {
        "id": "PA-421",
        "title": "Tidy up the decision rule",
        "kind": "auth",
        "old": logic.decide_current,
        "new": logic.decide_tidied,
        "touches": ["decision"],
    },
    {
        "id": "PA-423",
        "title": "Plainer wording on the result letter",
        "kind": "text",
        "old": logic.letter_current,
        "new": logic.letter_plain,
        "touches": [],
    },
]


def find(change_id):
    return next((c for c in CHANGES if c["id"] == change_id), None)


def diff(change):
    old, new = (inspect.getsource(change[k]).splitlines() for k in ("old", "new"))
    new = [new[0].replace(change["new"].__name__, change["old"].__name__), *new[1:]]
    return list(difflib.unified_diff(old, new, "main", "proposed", lineterm="", n=2))


def tier(change):
    touched = change["touches"]
    if "decision" in touched:
        return "verify", "It can change whether a member gets care."
    if "codes" in touched:
        return "verify", "It can change which conditions are reported for risk adjustment."
    if "member data" in touched:
        return "verify", "It changes what member data is written down."
    return "trust", "It changes wording only. No decision, code mapping or member data."


def summary(change):
    key, why = tier(change)
    return {"id": change["id"], "title": change["title"], "tier": key, "tier_name": TIERS[key], "why": why}


def _compare(golden, old, new):
    rows = []
    for request, expected, label in golden:
        before, after = old(request), new(request)
        rows.append(
            {"member": request["member"], "case": label, "expected": expected, "before": before, "after": after}
        )
    return rows


def _logged(fn, request):
    lines = []
    handler = logging.Handler()
    handler.emit = lambda record: lines.append(record.getMessage())
    logic.log.addHandler(handler)
    logic.log.setLevel(logging.INFO)
    try:
        fn(request)
    finally:
        logic.log.removeHandler(handler)
    return lines


def _forecast(old, new):
    sample = cases.sample_requests()
    before = [old(r) for r in sample]
    after = [new(r) for r in sample]
    return {
        "requests": len(sample),
        "changed": sum(a != b for a, b in zip(before, after)),
        "denied_before": round(100 * before.count("deny") / len(sample), 1),
        "denied_after": round(100 * after.count("deny") / len(sample), 1),
    }


def verify(change):
    kind, old, new = change["kind"], change["old"], change["new"]
    out = {"id": change["id"], "rows": [], "forecast": None, "log_lines": [], "findings": []}
    if kind == "auth":
        out["check"] = "Golden prior auth cases"
        out["rows"] = _compare(cases.AUTH_GOLDEN, old, new)
        out["forecast"] = _forecast(old, new)
    elif kind == "codes":
        cache = {}
        out["check"] = "Golden code mapping cases, run in one process as production would"
        out["rows"] = _compare(cases.CODE_GOLDEN, old, lambda r: new(r, cache))
    elif kind == "log":
        out["check"] = "Member identifier scan of everything logged"
        request = cases.AUTH_GOLDEN[0][0]
        out["log_lines"] = _logged(new, request)
        leaked = [k for k in ("member", "name", "dob") if any(request[k] in line for line in out["log_lines"])]
        if leaked:
            names = {"member": "member ID", "name": "name", "dob": "date of birth"}
            out["findings"] = [f"The log now holds the {names[k]}." for k in leaked]
    else:
        out["check"] = "Letter renders for every outcome"
        out["log_lines"] = [new(d) for d in ("approve", "deny", "pend")]
    wrong = [r for r in out["rows"] if r["after"] != r["expected"]]
    if wrong:
        out["findings"] = [f"{len(wrong)} of {len(out['rows'])} hand-checked cases now get the wrong answer."]
    out["blocked"] = bool(out["findings"])
    return out
