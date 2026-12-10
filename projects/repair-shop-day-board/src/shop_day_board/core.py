"""Release gate for the team that builds the shop product: rules decide, the model only explains."""
import json
import re
from pathlib import Path

SPEC = json.loads((Path(__file__).parent / "spec.json").read_text())
RULES = SPEC["rules"]
CASES = SPEC["cases"]
BY_ID = {c["id"]: c for c in CASES}
CITE = re.compile(r"\[(R\d+)\]")

OPS = {
    "lt": lambda a, b: a < b, "le": lambda a, b: a <= b, "gt": lambda a, b: a > b, "ge": lambda a, b: a >= b,
    "eq": lambda a, b: a == b, "ne": lambda a, b: a != b,
    "in": lambda a, b: a in b, "notin": lambda a, b: a not in b,
    "has": lambda a, b: b in a, "lacks": lambda a, b: b not in a,
}


def evaluate_rule(rule: dict, facts: dict) -> dict:
    key = rule["field"]
    if key not in facts or facts[key] is None:
        return {"id": rule["id"], "title": rule["title"], "sev": rule["sev"], "status": "unknown",
                "evidence": f"{key}: not provided", "why": rule["why"], "fix": rule["fix"]}
    got = facts[key]
    ok = OPS[rule["op"]](got, rule["value"])
    return {"id": rule["id"], "title": rule["title"], "sev": rule["sev"], "status": "pass" if ok else "fail",
            "evidence": f"{key} = {json.dumps(got)} (needs {rule['op']} {json.dumps(rule['value'])})",
            "why": rule["why"], "fix": rule["fix"]}


def check(facts: dict) -> dict:
    results = [evaluate_rule(r, facts) for r in RULES]
    fails = [r for r in results if r["status"] == "fail"]
    unknown = [r for r in results if r["status"] == "unknown"]
    if unknown:
        verdict = "needs-info"
    elif any(r["sev"] == "block" for r in fails):
        verdict = "block"
    elif fails:
        verdict = "review"
    else:
        verdict = "pass"
    return {"verdict": verdict, "results": results, "failed": [r["id"] for r in fails],
            "unknown": [r["id"] for r in unknown]}


def offline_narrative(res: dict) -> str:
    if res["verdict"] == "needs-info":
        miss = ", ".join(f"[{i}]" for i in res["unknown"])
        return f"NEEDS INFO: the decision cannot be made without the missing facts behind {miss}. Nothing is approved or blocked yet."
    if res["verdict"] == "pass":
        return "PASS: every rule holds on the facts given. No change needed."
    bad = [r for r in res["results"] if r["status"] == "fail"]
    why = " ".join(f"[{r['id']}] {r['why']}" for r in bad[:3])
    fix = " ".join(f"[{r['id']}] {r['fix']}" for r in bad[:3])
    return f"{res['verdict'].upper()}: {why} FIX: {fix}"


SYSTEM = (
    "You are a careful reviewer. Use only the failing rules given, cite them as [R1]-style ids. "
    "Reply with exactly two lines:\nWHY: one sentence citing the rule ids\nFIX: one concrete next step citing the rule id"
)


def build_prompt(case_title: str, res: dict) -> str:
    bad = [r for r in res["results"] if r["status"] == "fail"]
    lines = "\n".join(f"[{r['id']}] {r['title']}: {r['evidence']}" for r in bad)
    return f"{case_title}\nVerdict from code: {res['verdict']}\nFailing rules:\n{lines}"


def verify(text: str, valid: set[str]) -> dict:
    cites = CITE.findall(text)
    bad = sorted({c for c in cites if c not in valid})
    if not cites:
        return {"valid": False, "reason": "no rule ids cited", "cites": []}
    if bad:
        return {"valid": False, "reason": f"cited ids not among the failing rules: {', '.join(bad)}", "cites": cites}
    return {"valid": True, "reason": "every cited id is a failing rule shown above", "cites": sorted(set(cites))}
