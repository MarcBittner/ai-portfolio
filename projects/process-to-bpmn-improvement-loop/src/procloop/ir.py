"""Plain-English process text -> block tree. Code owns structure; a model may only classify steps."""

import re
from dataclasses import dataclass

KINDS = ("user", "service", "agent")
ROLES = (
    "analyst|adjuster|manager|reviewer|officer|underwriter|clerk|approver|specialist|"
    "customer|applicant|employee"
)
_ROLE = re.compile(rf"\b(?:an?|the)?\s*((?:\w+\s){{0,2}}?(?:{ROLES}))\b", re.I)
_AGENT = re.compile(r"\b(ai|agent|model|llm|classif\w+|summari[sz]\w*|triage\w*|draft\w*)\b", re.I)
_SERVICE = re.compile(
    r"\b(automatically|automated|sends?|notif\w+|calls?|updates?|records?|extracts?|posts?|"
    r"validates?|checks?|disburses?|generates?|estimates?|reimburses?)\b",
    re.I,
)
_IF = re.compile(r"^if (.+?), (.+?)(?:;? otherwise,? (.+?))?\.?$", re.I)


@dataclass
class Step:
    text: str
    kind: str
    who: str
    name: str
    source: str = "rules"


def short(text: str, limit: int = 44) -> str:
    t = re.sub(r"\b(automatically|the|a|an)\b\s*", "", text.strip().rstrip("."), flags=re.I)
    t = re.sub(r"\s+", " ", t).strip()
    t = t[:1].upper() + t[1:]
    return t if len(t) <= limit else t[: limit - 1].rstrip() + "…"


def classify(text: str, degrade: bool = False) -> tuple[str, str]:
    if degrade:
        return "user", "Assignee"
    if re.match(r"^(the )?system\b", text, re.I):
        return "service", "System"
    if _AGENT.search(text):
        return "agent", "AI agent"
    m = _ROLE.search(text)
    if m:
        return "user", m.group(1).strip().capitalize()
    if _SERVICE.search(text):
        return "service", "System"
    return "user", "Assignee"


def _sentences(text: str) -> list[str]:
    out = []
    for line in text.splitlines():
        line = re.sub(r"^\s*(\d+[.)]|[-*])\s*", "", line).strip()
        out += [s.strip() for s in re.split(r"(?<=\.)\s+(?=[A-Z])", line) if s.strip()]
    return out


def parse(text: str, model_kinds: dict[int, tuple[str, str]] | None = None, degrade: bool = False):
    """Returns (process dict, steps list). model_kinds maps action index -> (kind, name)."""
    steps: list[Step] = []

    def action(t: str) -> dict:
        i = len(steps)
        kind, who = classify(t, degrade)
        name, source = short(t), "rules"
        if model_kinds and i in model_kinds and not degrade:
            kind, mname = model_kinds[i]
            name = mname or name
            source = "model"
            who = who if kind == "user" and who not in ("System", "AI agent") else (
                "AI agent" if kind == "agent" else "System" if kind == "service" else "Assignee"
            )
        steps.append(Step(t, kind, who, name, source))
        return {"t": "task", "id": f"T{i + 1}", "name": name, "kind": kind, "who": who}

    blocks, gates = [], 0
    for s in _sentences(text):
        m = _IF.match(s)
        if m:
            gates += 1
            cond = re.sub(r"^(the )", "", m.group(1).strip(), flags=re.I)
            then = [action(m.group(2))]
            other = [action(m.group(3))] if m.group(3) else []
            blocks.append({"t": "split", "id": f"G{gates}", "cond": cond, "then": then, "else": other})
        else:
            blocks.append(action(s))
    return {"blocks": blocks}, steps


def walk(blocks):
    for b in blocks:
        if b["t"] == "task":
            yield b
        else:
            yield from walk(b["then"])
            yield from walk(b["else"])


def counts(proc) -> dict:
    tasks = list(walk(proc["blocks"]))

    def gw(bl):
        return sum(1 + gw(b["then"]) + gw(b["else"]) for b in bl if b["t"] == "split")

    return {"tasks": len(tasks), "gateways": gw(proc["blocks"])}
