"""Six assessment questions answered from retrieved evidence, with a validated structured reply."""
import datetime as dt
import re
from typing import Literal

from pydantic import BaseModel, ValidationError

from .tracing import span

AS_OF = dt.date(2026, 12, 1)
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December")


class Finding(BaseModel):
    status: Literal["met", "gap", "no_evidence"]
    quote: str = ""


def _age_days(match: re.Match) -> int:
    day, month, year = match.group("day"), match.group("month"), match.group("year")
    return (AS_OF - dt.date(int(year), MONTHS.index(month) + 1, int(day))).days


DATE = rf"(?P<day>\d{{1,2}}) (?P<month>{'|'.join(MONTHS)}) (?P<year>20\d\d)"

QUESTIONS = [
    {"id": "mfa", "control": "Admin MFA", "ask": "Is multi-factor authentication required for administrator access?",
     "find": r"multi-factor authentication is (?P<not>not )?(required|enforced) for [^.]*administrator[^.]*",
     "met": lambda m: not m.group("not")},
    {"id": "encrypt", "control": "Encryption at rest", "ask": "Is customer data encrypted at rest?",
     "find": r"customer data is (?P<not>not )?encrypted at rest[^.]*", "met": lambda m: not m.group("not")},
    {"id": "pentest", "control": "Penetration test", "ask": "Was a penetration test performed in the last 12 months?",
     "find": rf"penetration test[^.]*?completed on {DATE}", "met": lambda m: _age_days(m) <= 365},
    {"id": "breach", "control": "Breach notice 48h", "ask": "Are customers notified of a security breach within 48 hours?",
     "find": r"notif\w+ [^.]*?within (?P<hours>\d+) hours[^.]*", "met": lambda m: int(m.group("hours")) <= 48},
    {"id": "subproc", "control": "Subprocessors", "ask": "Are subprocessors and their data locations listed?",
     "find": r"subprocessors?[^.]*?hosted in [^.]*", "met": lambda m: True},
    {"id": "restore", "control": "Restore test", "ask": "Was a backup restore tested in the last 12 months?",
     "find": rf"restore test[^.]*?passed on {DATE}", "met": lambda m: _age_days(m) <= 365},
]


def read(question: dict, chunks: list[dict]) -> tuple[Finding, dict | None]:
    for c in chunks:
        m = re.search(question["find"], c["text"], re.IGNORECASE)
        if m:
            return Finding(status="met" if question["met"](m) else "gap", quote=m.group(0).strip()), c
    return Finding(status="no_evidence"), None


def _squash(text: str) -> str:
    return " ".join(text.lower().split()).strip(" .\"'")


def validate(text: str, chunks: list[dict]) -> tuple[Finding, dict | None]:
    """Reject anything that is not the schema, or that cites words the evidence does not contain."""
    found = re.search(r"\{.*\}", text, re.DOTALL)
    try:
        finding = Finding.model_validate_json(found.group(0) if found else text)
    except ValidationError as e:
        raise ValueError("reply is not the required JSON shape") from e
    if finding.status == "no_evidence":
        return finding, None
    quote = _squash(finding.quote)
    for c in chunks:
        if len(quote) >= 12 and quote in _squash(c["text"]):
            return finding, c
    raise ValueError("quoted text is not in the evidence")


def prompt(question: dict, chunks: list[dict]) -> str:
    evidence = "\n".join(f"[{c['doc']}, {c['where']}] {c['text']}" for c in chunks)
    return f"Question: {question['ask']}\nAssessment date: {AS_OF:%d %B %Y}\nEvidence:\n{evidence}"


def assess(session, throttled: list[str], budget: float) -> list[dict]:
    from .gateway import AllProvidersFailed, BudgetExceeded

    out = []
    for q in QUESTIONS:
        with span(session.tracer, "rag.retrieve", question=q["id"]) as s:
            chunks = session.index.search(q["ask"], k=4)
            s.set_attribute("chunks", len(chunks))
        row = {"id": q["id"], "control": q["control"], "question": q["ask"]}
        reply = read(q, chunks)[0].model_dump_json()
        with span(session.tracer, "llm.call", question=q["id"]) as s:
            try:
                r = session.gateway.complete(prompt(q, chunks), reply, throttled, budget)
            except (BudgetExceeded, AllProvidersFailed) as e:
                s.set_attribute("stopped", str(e))
                out.append({**row, "status": "not_run", "why": str(e), "quote": "", "source": "", "provider": "",
                            "cost": 0, "cached": False, "attempts": []})
                continue
            s.set_attribute("provider", r["provider"])
            s.set_attribute("cost_usd", round(r["cost"], 7))
            s.set_attribute("cached", r["cached"])
        finding, c = validate(r["text"], chunks)
        out.append({**row, "status": finding.status, "why": "", "quote": finding.quote,
                    "source": f"{c['doc']}, {c['where']}" if c else "", "provider": r["provider"],
                    "cost": r["cost"], "cached": r["cached"], "attempts": r["attempts"]})
    return out
