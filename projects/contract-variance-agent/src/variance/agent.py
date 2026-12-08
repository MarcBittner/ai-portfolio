"""Investigation agent. The model proposes the next tool; code checks the precondition and owns every number."""

import re
from collections.abc import Callable

from . import extract
from .data import Clause, Line, World, money

ARMS = {
    "A": "Base rate only",
    "B": "+ amendments by date of service",
    "C": "+ exceptions and volume tiers, abstain on unread clauses",
}
USES = {"A": {"base"}, "B": {"base", "amend"}, "C": {"base", "amend", "exception", "tier"}}

Chat = Callable[..., dict]


def read_terms(clauses: list[Clause], extra: dict[str, dict] | None = None) -> tuple[dict, list[Clause]]:
    found, unread = {}, []
    for c in clauses:
        got = extract.by_rules(c.kind, c.text) or (extra or {}).get(c.id)
        if got:
            found[c.kind] = {**got, "clause": c.id}
        else:
            unread.append(c)
    return found, unread


def price(line: Line, terms: dict, uses: set[str]) -> tuple[float, str] | None:
    if "base" not in terms:
        return None
    rate, why = terms["base"]["rate"], terms["base"]["clause"]
    if "amend" in uses and "amend" in terms and line.date >= terms["amend"]["effective"]:
        rate, why = terms["amend"]["rate"], terms["amend"]["clause"]
    if "tier" in uses and "tier" in terms and line.qty >= terms["tier"]["min_qty"]:
        rate, why = terms["tier"]["rate"], terms["tier"]["clause"]
    if "exception" in uses and line.flag and "exception" in terms:
        rate, why = terms["exception"]["rate"], terms["exception"]["clause"]
    return rate, why


def assess(world: World, line: Line, arm: str = "C", extra: dict | None = None) -> dict:
    clauses = [c for c in world.clauses if c.code == line.code]
    terms, unread = read_terms(clauses, extra)
    uses = USES[arm]
    blocking = [c.id for c in unread if c.kind in uses and (c.kind != "exception" or line.flag)]
    priced = price(line, terms, uses)
    if priced is None or (arm == "C" and blocking):
        return {"status": "needs_reading", "variance": 0.0, "unread": blocking}
    rate, clause = priced
    expected = round(rate * line.qty, 2)
    gap = expected - line.amount if line.area == "managed_care" else line.amount - expected
    gap = round(gap, 2) if gap > 0.5 else 0.0
    return {
        "status": "opportunity" if gap else "clear",
        "variance": gap,
        "rate": rate,
        "expected": expected,
        "clause": clause,
        "unread": [],
    }


def queue(world: World, extra: dict | None = None) -> list[dict]:
    rows = []
    for line in world.lines:
        a = assess(world, line, "C", extra)
        naive = assess(world, line, "A", extra)
        if a["status"] != "clear" or naive["variance"]:
            rows.append({**line.__dict__, "name": world.terms[line.code].name, "base_only_variance": naive["variance"], **a})
    order = {"opportunity": 0, "needs_reading": 1, "clear": 2}
    return sorted(rows, key=lambda r: (order[r["status"]], -r["variance"], -r["base_only_variance"], r["id"]))


STEPS = [("read_contract", ["base"]), ("read_amendments", ["amend"]), ("check_exceptions", ["exception", "tier"])]


def investigate(world: World, line: Line, chat: Chat, visitor: str = "") -> dict:
    """The plan is fixed; the model is used only where rules fail, and every reading it returns is checked."""
    extra: dict[str, dict] = {}
    trace: list[dict] = []
    for tool, kinds in STEPS:
        evidence = []
        for c in (c for c in world.clauses if c.code == line.code and c.kind in kinds):
            got, how, attempts = extract.by_rules(c.kind, c.text), "rules", []
            if got is None:
                got, how, attempts = read_with_model(c, chat, visitor)
                if got:
                    extra[c.id] = got
            evidence.append({"clause": c.id, "text": c.text, "terms": got, "read_by": how, "attempts": attempts})
        trace.append({"tool": tool, "evidence": evidence})
    result = assess(world, line, "C", extra)
    trace.append({"tool": "recompute", "evidence": []})
    return {"line": line.__dict__, "trace": trace, "result": result}


def read_with_model(clause: Clause, chat: Chat, visitor: str = "") -> tuple[dict | None, str, list[dict]]:
    """One reading, and one retry that tells the model why the first was rejected."""
    ask = extract.prompt(clause.kind, clause.text)
    attempts: list[dict] = []
    why = ""
    for _ in range(2):
        feedback = f"\nYour last answer was rejected: {why}. Copy values from the clause." if why else ""
        reply = chat(extract.SYSTEM, ask + feedback, max_tokens=60, visitor=visitor)
        if not reply["ok"]:
            return None, f"unread: {reply['label']}", attempts
        got, why = extract.grounded(clause.kind, clause.text, reply["text"])
        attempts.append({"reply": reply["text"][:200], "check": why, "accepted": got is not None})
        if got:
            return got, f"model on try {len(attempts)}, {reply['label']}", attempts
    return None, f"model reading rejected: {why}", attempts


WRITER = (
    "Write two short sentences for a finance team: what is wrong and what to do next. "
    "Use only the numbers given. No greeting."
)


def template_memo(line: Line, name: str, r: dict) -> str:
    verb = "underpaid" if line.area == "managed_care" else "overcharged"
    action = "file a payment dispute" if line.area == "managed_care" else "request a credit memo"
    return (
        f"Line {line.id} ({name}) was {verb} by {money(r['variance'])}: expected {money(r['expected'])}, actual "
        f"{money(line.amount)} under clause {r['clause']}. Next step: {action} citing that clause."
    )


def foreign_numbers(text: str, source: str) -> list[str]:
    def amounts(s):
        return {extract.number(n) for n in re.findall(r"\$\s?\d[\d,]*(?:\.\d+)?", s.replace("$ ", "$"))}

    return [f"{v:,.2f}" for v in sorted(amounts(text) - amounts(source))]


def memo(line: Line, name: str, r: dict, chat: Chat, visitor: str = "") -> dict:
    facts = template_memo(line, name, r)
    reply = chat(WRITER, facts, max_tokens=90, visitor=visitor)
    if not reply["ok"]:
        return {"text": facts, "by": "template", "note": reply["label"]}
    bad = foreign_numbers(reply["text"], facts)
    if bad or money(r["variance"]).rstrip("0").rstrip(".") not in reply["text"]:
        note = f"model draft rejected: {'invented amount ' + ', '.join(bad) if bad else 'dropped the variance amount'}"
        return {"text": facts, "by": "template", "note": note, "rejected": reply["text"]}
    return {"text": reply["text"], "by": "model", "note": reply["label"]}
