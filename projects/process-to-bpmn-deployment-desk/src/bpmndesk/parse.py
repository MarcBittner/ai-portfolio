"""Plain-language process text -> validated step model. Rules decide; unparseable conditions are rejected."""
import re
from dataclasses import dataclass, field

SERVICE = re.compile(r"\b(verify|check|look ?up|fetch|retrieve|pay|post|update|record|call|validate)\b", re.I)
NOTIFY = re.compile(r"\b(notify|email|send|inform|message)\b", re.I)
AGENT = re.compile(r"\b(classify|summari[sz]e|draft|triage|extract|score)\b", re.I)
HUMAN = re.compile(r"\b(review|adjuster|manager|underwriter|sign[- ]?off|approves?|investigat\w+)\b", re.I)
TRIGGER = re.compile(r"^(?:a|an|the)\s+(.+?)\s+(?:is|are)\s+(received|submitted|opened|created|raised)$", re.I)
SYSTEM = re.compile(r"\b(?:in|against|with|via)\s+the\s+([a-z ]+?)\s+system\b", re.I)
COND = re.compile(
    r"^(?:if|when)\s+(?:the\s+)?(?P<var>[a-z][a-z ]*?)\s+(?:is\s+)?"
    r"(?P<op>over|above|greater than|more than|under|below|less than|at least|at most)\s+(?P<n>\d+(?:\.\d+)?)\s*,?\s*(?P<rest>.*)$",
    re.I,
)
OPS = {"over": ">", "above": ">", "greater than": ">", "more than": ">", "under": "<", "below": "<",
       "less than": "<", "at least": ">=", "at most": "<="}


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


@dataclass
class Step:
    id: str
    name: str
    kind: str
    job_type: str = ""
    system: str = ""


@dataclass
class Branch:
    gateway_id: str
    merge_id: str
    condition: str
    var: str
    yes: Step
    no: Step | None


@dataclass
class Model:
    title: str
    trigger: str
    items: list = field(default_factory=list)
    errors: list = field(default_factory=list)


def classify(text: str, idx: int) -> Step:
    t = text.strip().rstrip(".")
    sysm = SYSTEM.search(t)
    system = slug(sysm.group(1)) if sysm else ""
    name = t[0].upper() + t[1:]
    if AGENT.search(t):
        kind, job = "agent", "io.camunda.agent:" + slug(AGENT.search(t).group(1))
    elif HUMAN.search(t) and not SERVICE.search(t):
        kind, job = "user", ""
    elif NOTIFY.search(t):
        kind, job = "service", "io.camunda:notify:1"
    elif SERVICE.search(t) or system:
        kind, job = "service", f"legacy:{system or 'system'}:{slug(SERVICE.search(t).group(1)) if SERVICE.search(t) else 'call'}"
    else:
        kind, job = "user", ""
    return Step(f"t{idx}", name[:70], kind, job, system)


def parse(text: str) -> Model:
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text.strip()) if s.strip()]
    m = Model(title="process", trigger="")
    if not sentences:
        m.errors.append("empty description")
        return m
    first = sentences[0].rstrip(".")
    tm = TRIGGER.match(first)
    if tm:
        m.trigger = f"{tm.group(1)} {tm.group(2)}".capitalize()
        m.title = slug(tm.group(1))
        sentences = sentences[1:]
    else:
        m.trigger = "Process started"
    n = 0
    for s in sentences:
        s = s.rstrip(".")
        if re.match(r"^(if|when)\b", s, re.I):
            cm = COND.match(s)
            if not cm:
                m.errors.append(f"condition is not machine-readable: '{s[:80]}' (need '<variable> over|under <number>')")
                continue
            rest = cm.group("rest")
            parts = re.split(r",?\s*(?:otherwise|else)\s*,?\s*", rest, maxsplit=1, flags=re.I)
            if not parts[0].strip():
                m.errors.append(f"condition has no action: '{s[:80]}'")
                continue
            n += 1
            yes = classify(parts[0], n * 10 + 1)
            no = classify(parts[1], n * 10 + 2) if len(parts) > 1 and parts[1].strip() else None
            var = slug(cm.group("var"))
            cond = f"= {var} {OPS[cm.group('op').lower()]} {cm.group('n')}"
            m.items.append(Branch(f"gw{n}", f"mg{n}", cond, var, yes, no))
        else:
            n += 1
            m.items.append(classify(s, n))
    if not m.items and not m.errors:
        m.errors.append("no steps found")
    return m
