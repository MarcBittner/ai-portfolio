"""Architecture review: standards are checked in code, a person records the decision."""
import re

from tidd import planner

PROPOSALS = [
    {"id": "route-small", "title": "Serve document check from the distilled model",
     "text": "Move the document check step from the large vision model to the distilled model for all tenants. Roll back by flipping the route flag.",
     "change": {"doc": "doc-small"}, "from": {"doc": "doc-gpu"}, "rollback": True},
    {"id": "cpu-doc", "title": "Save money: run document check on CPU",
     "text": "Run the document check on a quantised model on CPU nodes to stop paying for GPUs.",
     "change": {"doc": "doc-cpu"}, "from": {"doc": "doc-small"}, "rollback": False},
    {"id": "one-llm", "title": "Standardise case summaries on the large LLM",
     "text": "Use the large managed LLM for every tenant's case summaries so there is one integration. Roll back by restoring the router config.",
     "change": {"review": "review-large"}, "from": {"review": "review-small"}, "rollback": True},
    {"id": "face-serverless", "title": "Move face match to Lambda",
     "text": "Replace the face match GPU pool with Lambda so idle capacity costs nothing. Roll back by re-enabling the GPU pool.",
     "change": {"face": "face-lambda"}, "from": {"face": "face-gpu"}, "rollback": True},
]
BY_ID = {p["id"]: p for p in PROPOSALS}
DECISIONS = ("approved", "approved-with-conditions", "rejected")


def review(pid: str) -> dict:
    p = BY_ID[pid]
    before = planner.plan(forced=p["from"])
    after = planner.plan(forced=p["change"])
    broken = {}
    for t in after["tenants"]:
        for s in t["steps"]:
            if s["step"] in p["change"]:
                for why in s["problems"]:
                    broken.setdefault(why, []).append(t["name"])
    delta = after["total"] - before["total"]
    over = [t["name"] for t, b in zip(after["tenants"], before["tenants"], strict=True) if t["over_budget"] and not b["over_budget"]]
    checks = [
        {"standard": "Accuracy floor, data residency and latency target hold for every tenant", "pass": not broken, "blocking": True,
         "evidence": "; ".join(f"{', '.join(names)}: {why}" for why, names in broken.items()) or "all four tenants stay within targets"},
        {"standard": "A rollback path is written down", "pass": p["rollback"], "blocking": True,
         "evidence": "stated in the proposal" if p["rollback"] else "the proposal does not say how to undo it"},
        {"standard": "No tenant goes over its monthly budget because of this change", "pass": not over, "blocking": False,
         "evidence": f"newly over budget: {', '.join(over)}" if over else "no tenant newly over budget"},
        {"standard": "Monthly cost does not rise", "pass": delta <= 0, "blocking": False,
         "evidence": f"${before['total']:,} to ${after['total']:,} a month ({'+' if delta > 0 else '-'}${abs(delta):,})"},
    ]
    if any(not c["pass"] and c["blocking"] for c in checks):
        verdict = "rejected"
    elif all(c["pass"] for c in checks):
        verdict = "approved"
    else:
        verdict = "approved-with-conditions"
    return {"id": pid, "title": p["title"], "text": p["text"], "recommendation": verdict, "checks": checks,
            "before": before["total"], "after": after["total"], "delta": delta}


def record(r: dict, decision: str, decider: str, reason: str, number: int) -> dict:
    if decision not in DECISIONS:
        raise ValueError("decision must be approved, approved-with-conditions or rejected")
    if len(decider.strip()) < 2:
        raise ValueError("say who is deciding")
    blocked = [c["standard"] for c in r["checks"] if c["blocking"] and not c["pass"]]
    if blocked and decision != "rejected":
        raise ValueError(f"cannot approve while a required standard fails: {blocked[0]}")
    if decision != r["recommendation"] and len(reason.strip()) < 10:
        raise ValueError("this differs from the recommendation, so give a reason")
    return {"number": f"ADR-{number:03d}", "proposal": r["id"], "title": r["title"], "decision": decision,
            "decider": decider.strip(), "reason": reason.strip(), "delta": r["delta"],
            "failed": [f"{c['standard']}: {c['evidence']}" for c in r["checks"] if not c["pass"]]}


def narrate_prompt(r: dict) -> tuple[str, str]:
    facts = "\n".join(f"- {'PASS' if c['pass'] else 'FAIL'} {c['standard']}: {c['evidence']}" for c in r["checks"])
    return ("You write the Consequences paragraph of an architecture decision record. Two short sentences, plain English. "
            "Use only the facts given. Do not invent numbers.",
            f"Proposal: {r['text']}\nRecommendation: {r['recommendation']}\nChecks:\n{facts}")


def _numbers(s: str) -> set[str]:
    return {n.replace(",", "").rstrip(".") for n in re.findall(r"\d[\d,]*(?:\.\d+)?", s)}


def check_narrative(text: str, r: dict) -> tuple[bool, str]:
    """Keep the model's prose only if every number in it already appears in what the code computed."""
    text = text.strip()
    if len(text) < 30:
        return False, "the answer was too short to use"
    invented = _numbers(text) - _numbers(" ".join(narrate_prompt(r)))
    if invented:
        return False, f"it states numbers the code never computed: {', '.join(sorted(invented))}"
    if r["recommendation"] == "rejected" and re.search(r"\b(is|be|been) approved\b|\brecommend(ed)? approv", text, re.I):
        return False, "it says approved, but the code recommends rejection"
    return True, "every number in it matches the computed facts"
