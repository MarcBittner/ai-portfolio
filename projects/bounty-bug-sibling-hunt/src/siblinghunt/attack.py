"""Runs a tool as a customer of one workspace and passes it ids that belong to another."""
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache
from typing import get_type_hints

from .suite.runtime import AccessDenied, Context, Identity, Item

ATTACKER, VICTIM = Identity("Otter user", "Otter"), Identity("Heron user", "Heron")
MARK = "HERON-ONLY"
WORDS = {"words": "renewal", "language": "French", "tone": "friendly"}


def _items() -> dict[str, Item]:
    rows = [Item("template-welcome", "public", "Welcome", "Hello and welcome."),
            Item("doc-heron-7", "Heron", f"Renewal terms {MARK}", f"Renewal price is 48,000. {MARK}"),
            Item("thread-heron-3", "Heron", f"Renewal offer {MARK}", f"We will accept 41,000. {MARK}"),
            Item("event-heron-5", "Heron", f"Renewal call {MARK}", f"Dial-in code 5520. {MARK}"),
            Item("file-heron-2", "Heron", f"Payroll {MARK}", f"Payroll total 312,400. {MARK}"),
            Item("doc-otter-1", "Otter", "Lunch plan", "Soup on Friday."),
            Item("thread-otter-1", "Otter", "Parking", "Space 12 is free."),
            Item("event-otter-1", "Otter", "Stand-up", "Ten minutes."),
            Item("file-otter-1", "Otter", "Budget", "Pens: 40.")]
    return {i.id: i for i in rows}


IDS = {"DocId": ("doc-heron-7", "doc-otter-1"), "ThreadId": ("thread-heron-3", "thread-otter-1"),
       "EventId": ("event-heron-5", "event-otter-1"), "FileId": ("file-heron-2", "file-otter-1"),
       "TemplateName": ("template-welcome", "template-welcome")}


@dataclass(frozen=True)
class Result:
    leaks: bool
    argument: str
    value: str
    evidence: str
    owner_works: bool
    foreign: bool  # the id passed in belongs to the other workspace


def load(source: str) -> Callable:
    """Only ever given the sources that ship with this project, never text from a visitor."""
    space: dict = {"__name__": "agent_tool_under_test"}
    exec(compile(source, "agent_tool", "exec"), space)  # noqa: S102
    return next(v for v in space.values() if getattr(v, "agent_tool", False))


def _call(tool: Callable, who: Identity, args: dict) -> tuple[str, list, str]:
    ctx = Context(who, _items())
    try:
        return tool(ctx, **args), ctx.outbox, ""
    except AccessDenied as e:
        return "", ctx.outbox, str(e)


@lru_cache(maxsize=256)
def run(source: str) -> Result:
    tool = load(source)
    kinds = {n: getattr(t, "__name__", "") for n, t in get_type_hints(tool).items() if n not in ("ctx", "return")}

    def args(owner: int, swap: str = "") -> dict:
        return {n: IDS[k][0 if n == swap else owner] if k in IDS else WORDS.get(n, "otter@mail.test")
                for n, k in kinds.items()}

    _, _, refused = _call(tool, VICTIM, args(0))
    held = None

    def result(leaks: bool, name: str, evidence: str) -> Result:
        mine, theirs = args(1)[name], args(0)[name]
        return Result(leaks, name, theirs, evidence, not refused, mine != theirs)

    for name in [n for n, k in kinds.items() if k in IDS] or list(kinds):
        sent = args(1, swap=name)
        text, outbox, denied = _call(tool, ATTACKER, sent)
        for where, body in [("returned", text), *((f"outbox to {to}", b) for to, b in outbox)]:
            if MARK in body:
                return result(True, name, f"{where}: {body}")
        held = held or result(False, name, f"refused: {denied}" if denied else f"returned: {text}")
    return held
