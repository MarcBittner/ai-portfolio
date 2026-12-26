"""Calls: the sample desk, the labelled past calls, and a call pasted by the reader."""
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import yaml

DATA = Path(__file__).parent / "data"
REASONS = {"too_old": "Too old", "at_fault": "Caller at fault", "has_lawyer": "Has a lawyer", "no_injury": "No injury"}


@dataclass(frozen=True)
class Line:
    n: int
    agent: bool
    text: str


@dataclass(frozen=True)
class Call:
    id: str
    called: date
    reason: str
    lines: tuple[Line, ...]
    caller: str = ""
    phone: str = ""
    born: date | None = None
    form_state: str = ""
    rep_note: str = ""


def split_lines(text: str) -> tuple[Line, ...]:
    out = []
    for raw in text.replace("\r", "").split("\n"):
        raw = " ".join(raw.replace("’", "'").split())
        if not raw:
            continue
        label = re.match(r"(?i)^(a|agent|rep|intake|c|caller|client|customer)\s*:\s*(.*)$", raw)
        agent = bool(label) and label[1].lower() in ("a", "agent", "rep", "intake")
        out.append(Line(len(out) + 1, agent, label[2] if label else raw))
    return tuple(out)


def own_call(text, reason, state, born, called, caller="") -> Call:
    return Call("own", called, reason, split_lines(text), caller, "", born, state)


def _load(name: str) -> list[dict]:
    return yaml.safe_load((DATA / name).read_text(encoding="utf8"))


def _call(d: dict) -> Call:
    return Call(d["id"], d["called"], d["reason"], split_lines(d["text"]), d.get("caller", ""), d.get("phone", ""),
                d["born"], d["form_state"], d.get("rep_note", ""))


RULES: dict[str, dict] = _load("rules.yaml")
DESK = {d["id"]: _call(d) for d in _load("desk.yaml")}
_past = _load("past.yaml")
PAST = {d["id"]: _call(d) for d in _past}
LABELS = {d["id"]: d["label"] for d in _past}
LABEL_WHY = {d["id"]: d["why"] for d in _past}
