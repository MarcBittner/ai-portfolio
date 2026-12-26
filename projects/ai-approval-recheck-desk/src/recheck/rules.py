"""The standards. Each one is a question about what can reach where in the design."""
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from .design import PERSONAL, Design

BOOK = yaml.safe_load((Path(__file__).parent / "standards.yaml").read_text("utf8"))
LIMITS, STANDARDS, TESTS, VENDORS = BOOK["limits"], BOOK["standards"], BOOK["tests"], BOOK["vendors"]
WORDS = {"public": "public facts", "internal": "internal data", "contact": "contact details",
         "purchases": "purchase history", "candidate": "applicant data"}

# The path is drawn for the most telling kind of personal data.
PATH_FIRST = ["candidate", "purchases", "contact"]

# What a control on a flow holds back. Everything else passes, also through a model.
STOPS = {
    "masked": PERSONAL | {"no_consent"},
    "consent": {"no_consent"},
    "fixed_fields": {"stranger", "customer"},
    "person_approves": {"stranger", "customer", "by_model"},
    "needs_personal": set(),
}


@dataclass
class Finding:
    standard: str
    part: str
    why: str
    paths: list = field(default_factory=list)
    labels: set = field(default_factory=set)


def origins(d: Design) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for k, p in d.parts.items():
        labels = set(p.holds)
        if p.written_by in ("stranger", "customer"):
            labels.add(p.written_by)
        if p.kind == "model":
            labels.add("by_model")
        if labels & {"contact", "purchases"}:
            labels.add("no_consent")
        for x in labels:
            out.setdefault(x, []).append(k)
    return out


class Reach:
    """For each label, the parts it gets to and the shortest way there."""

    def __init__(self, d: Design):
        self.d = d
        self.at: dict[str, set[str]] = {k: set() for k in d.parts}
        self.came: dict[str, dict[str, str | None]] = {}
        stops = [(f.src, f.dst, set().union(*(STOPS[m] for m in f.marks))) for f in d.flows]
        for label, starts in origins(d).items():
            came: dict[str, str | None] = dict.fromkeys(starts)
            queue = deque(starts)
            while queue:
                here = queue.popleft()
                for a, b, held in stops:
                    if a == here and b not in came and label not in held:
                        came[b] = here
                        queue.append(b)
            self.came[label] = came
            for k in came:
                self.at[k].add(label)

    def path(self, label: str, part: str) -> dict:
        steps, here = [], part
        while here is not None:
            steps.append({"id": here, "name": self.d.called(here), "kind": self.d.parts[here].kind})
            here = self.came[label][here]
        return {"label": label, "carries": {"stranger": "text by a stranger", "by_model": "what the model wrote",
                                            "no_consent": "customer data without consent"}.get(label, WORDS.get(label, label)),
                "steps": steps[::-1]}


def words(labels) -> str:
    return " and ".join(WORDS[x] for x in sorted(labels))


def findings(d: Design, limits: dict) -> list[Finding]:
    r = Reach(d)
    out = []

    def add(standard, part, why, show=(), labels=()):
        out.append(Finding(standard, part, why, [r.path(x, part) for x in show], set(labels)))

    acts = False
    for k, p in d.parts.items():
        at, name = r.at[k], d.called(k)
        if p.vendor:
            vendor = VENDORS.get(p.vendor)
            holds = at & set(WORDS) - {"public"}
            if not vendor:
                add("vendor_data", k, f"{name} runs at {p.vendor}, which is not in the vendor register.", labels=holds)
            elif bad := holds - set(vendor["allows"]):
                add("vendor_data", k, f"{name} runs at {vendor['name']}. The contract does not allow {words(bad)}.",
                    sorted(bad)[:2], bad)
        if p.kind == "action" and p.effect != "answer":
            acts = acts or "by_model" in at
            personal = at & PERSONAL
            if "stranger" in at and p.recipient == "any" and p.effect in ("send", "money", "write") and (
                    personal or p.effect != "send"):
                does = {"send": f"send {words(personal)} to an address it chooses" if personal else "",
                        "money": "pay money to an account it chooses", "write": "change records it chooses"}[p.effect]
                add("stranger_steers", k, f"Text by a stranger reaches the same assistant that can {does} through {name}.",
                    ["stranger", *sorted(personal, key=PATH_FIRST.index)[:1]], personal)
            if p.effect == "money" and "by_model" in at and (p.limit is None or p.limit > limits["refund"]):
                size = "without a limit" if p.limit is None else f"up to ${p.limit:g}"
                add("money_person", k, f"{name} pays {size} and nobody approves it. The standard allows ${limits['refund']:g}.",
                    ["by_model"])
            if p.effect == "decide" and "by_model" in at:
                add("people_decision", k, f"What the model wrote goes into {name} and no person decides.", ["by_model"])
        if p.kind == "action" and p.use == "marketing" and "no_consent" in at:
            add("marketing_consent", k, f"{name} is marketing and uses customer data that no consent filter has passed.",
                ["no_consent"])
        if p.kind == "copy" and at & PERSONAL and (p.keep_days is None or p.keep_days > limits["keep_days"]):
            time = "without an end" if p.keep_days is None else f"for {p.keep_days} days"
            add("keep_days", k, f"{name} keeps {words(at & PERSONAL)} {time}. The standard allows {limits['keep_days']}.",
                sorted(at & PERSONAL)[:1], at & PERSONAL)
        if p.kind == "model" and p.task == "calculate":
            add("exact_figure", k, f"{name} works out a figure itself. A model can get a sum wrong and still sound sure.")
    if acts and not d.off_switch:
        first = next(k for k, p in d.parts.items() if p.kind == "action" and p.effect != "answer" and "by_model" in r.at[k])
        add("off_switch", first, f"{d.called(first)} acts on what a model wrote and the design has no off switch.")
    return out


def keys(d: Design, limits: dict) -> frozenset:
    return frozenset((f.standard, f.part) for f in findings(d, limits))
