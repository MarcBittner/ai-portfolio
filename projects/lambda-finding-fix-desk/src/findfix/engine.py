"""Priority, replay and note checking. Code decides all three; the model only writes the note."""
import copy
import inspect
import re

from findfix import data, guard
from findfix.handlers import Cloud

SEVERITY = {"critical": 40, "high": 30, "medium": 20, "low": 10}
REACH = {"internet": (30, "reachable from the internet"), "authenticated": (15, "needs a signed-in user"), "internal": (-20, "no outside input reaches it")}
DATA = {"payment": (25, "touches payment data"), "business": (10, "touches business data"), "none": (0, "no sensitive data")}
SLA = {"P1": 7, "P2": 30, "P3": 90}


def score(f: dict) -> dict:
    s = data.SERVICES[f["service"]]
    parts = [[SEVERITY[f["scanner"]], f"highest reported severity: {f['scanner']}"], list(REACH[s["reach"]]), list(DATA[s["data"]])]
    if any("*" in p for p in s["iam"]):
        parts.append([10, "IAM role has a wildcard"])
    if any("pentest" in x for x in f["sources"]):
        parts.append([10, "a pentester reproduced it"])
    total = sum(p[0] for p in parts)
    priority = "P1" if total >= 70 else "P2" if total >= 45 else "P3"
    return {"score": total, "parts": parts, "priority": priority, "fix_within_days": SLA[priority]}


def summary(f: dict) -> dict:
    keys = ("id", "title", "kind", "service", "sources", "scanner", "defect", "fix", "attack_says")
    return {k: f[k] for k in keys} | score(f) | data.SERVICES[f["service"]]


def queue() -> list[dict]:
    return sorted((summary(f) for f in data.FINDINGS), key=lambda x: -x["score"])


def find(fid: str) -> dict | None:
    return next((f for f in data.FINDINGS if f["id"] == fid), None)


def code(f: dict) -> dict:
    return {side: inspect.getsource(f[side]) for side in ("before", "after")}


def _run(handler, event) -> str:
    cloud = Cloud()
    try:
        out = handler(copy.deepcopy(event), cloud)
    except Exception as e:  # noqa: BLE001 - a crash is a result worth showing
        out = {"statusCode": 500, "body": type(e).__name__}
    return "\n".join([f"{out['statusCode']} {out['body']}", *(f"log: {x}" for x in cloud.logs)])


def replay(f: dict) -> dict:
    result = {}
    for side in ("before", "after"):
        event = f.get("legit_before", f["legit"]) if side == "before" else f["legit"]
        attack, legit = _run(f[side], f["attack"]), _run(f[side], event)
        result[side] = {"attack": attack, "attack_worked": f["leak"] in attack, "legit": legit,
                        "legit_works": f["legit_has"] in legit,
                        "check": [x for x in guard.check(inspect.getsource(f[side])) if x["rule"] == f["kind"]]}
    b, a = result["before"], result["after"]
    result["verified"] = b["attack_worked"] and not a["attack_worked"] and a["legit_works"] and bool(b["check"]) and not a["check"]
    return result


def facts(f: dict) -> str:
    s = summary(f)
    return (f"Team: {s['team']}. Function: {f['before'].__name__} in service {f['service']}. Problem: {f['title']}. "
            f"Defect: {f['defect']} Fix: {f['fix']} Priority {s['priority']}, fix within {s['fix_within_days']} days.")


def template_note(f: dict) -> str:
    s = summary(f)
    return (f"{s['team']} team: {f['before'].__name__} in {f['service']} has a problem. {f['defect']} "
            f"Suggested change: {f['fix']} This is {s['priority']}, please ship it within {s['fix_within_days']} days.")


def check_note(text: str, f: dict) -> str:
    """Returns why a model draft is refused, or an empty string."""
    if f["before"].__name__ not in text:
        return f"does not name the function {f['before'].__name__}"
    allowed = set(re.findall(r"\d+", facts(f)))
    extra = [n for n in re.findall(r"\d+", text) if n not in allowed]
    if extra:
        return f"states a number that is not in the facts ({extra[0]})"
    if re.search(r"\b(already (been )?fixed|has been fixed|no action (is )?(needed|required)|false positive)\b", text, re.I):
        return "says there is nothing left to do while the finding is open"
    return ""
