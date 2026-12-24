"""Who may do a step, and where a workflow leaks. Plain rules: no model decides this."""

from .data import SENSITIVE

AGENT, DRAFT, PERSON = "agent", "draft", "person"
LABELS = {AGENT: "Agent does it", DRAFT: "Agent drafts, person approves", PERSON: "Person only"}


def classify(step: dict) -> tuple[str, list[str]]:
    if step.get("decision"):
        return PERSON, [f"It is a decision about {step['decision']}. Those stay with people."]
    if step.get("judgment"):
        return PERSON, [step["judgment"] if isinstance(step["judgment"], str) else "It needs a judgment about a person's situation."]
    reasons = []
    if not step.get("reversible", True):
        reasons.append("It cannot be undone once sent.")
    if step.get("source", "api") != "api":
        reasons.append(f"Its input comes from a {step['source']}, so a person checks what was read.")
    if SENSITIVE & set(step.get("writes", [])):
        reasons.append("It writes a sensitive field.")
    if reasons:
        return DRAFT, reasons
    return AGENT, ["Reversible, fed by a system interface, and no decision about a person."]


def gaps(steps: list[dict]) -> list[dict]:
    out, made = [], set()
    for s in steps:
        if s["handoff"] != "ticket":
            out.append({"step": s["id"], "kind": "untracked handoff", "detail": f"{s['name']}: the work arrives by {s['handoff']}, so nothing shows if it is waiting."})
        late = [f for f in s["reads"] if f not in made and any(f in t["writes"] for t in steps[steps.index(s) + 1:])]
        if late:
            out.append({"step": s["id"], "kind": "order", "detail": f"{s['name']}: needs {', '.join(late)} before the step that produces it."})
        if SENSITIVE & set(s["reads"]) and s["external"]:
            out.append({"step": s["id"], "kind": "data leaves", "detail": f"{s['name']}: sends {', '.join(sorted(SENSITIVE & set(s['reads'])))} outside the company."})
        made |= set(s["writes"])
    return out
