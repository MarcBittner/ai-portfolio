"""What the page shows for one fund, one press of the button and the visitor's choices."""

import json
from decimal import Decimal
from functools import lru_cache

from . import engine, funds, testrun, words
from .book import Line

RULE = ("The price goes out only when no open or asked difference could move it by one cent a share or more, "
        "counted before rounding, all of them added together in the worst direction. The accountant releases it; "
        "this page only says whether it may go.")


def cent_text(effect: Decimal) -> str:
    if not effect:
        return "no change"
    size = engine.cents(abs(effect))
    sign = "+" if effect > 0 else "−"
    return f"{sign}{size} cent{'' if size == 1 else 's'} a share"


def _row(line: Line) -> dict:
    return {
        "id": line.id, "line": line.number, "date": line.date.isoformat(), "what": words.KINDS[line.kind],
        "security": line.security, "shares": words.number(line.shares) if line.shares else "",
        "price": str(line.price) if line.price else "",
        "amount": words.money(line.amount) if line.amount else "",
        "ref": line.ref, "text": line.text, "due": line.due.isoformat() if line.due else "",
    }


def _difference(result: engine.Result, d: engine.Difference, choices: dict[int, str]) -> dict:
    month = result.month
    options = []
    for n, candidate in enumerate(d.candidates, 1):
        price = engine.judge(result, {**choices, d.number: str(n)}).price
        options.append({
            **words.cause(month, candidate), "choice": str(n), "effect": cent_text(candidate.effect),
            "price": engine.dollars(price), "proposed": candidate.proposed,
            "lines": sorted({x.id for p in candidate.parts for x in p.lines}),
        })
    return {
        "number": d.number, "status": d.status, "title": words.title(d), "options": options,
        "chosen": choices.get(d.number, "") if d.status == "asked" else "",
        "paper": words.paper(d), "note": words.open_note(month, d), "cited": list(d.cited),
        "could_move": f"{engine.cents(d.at_most)} cents a share",
        "assistant": {"verdict": d.assistant.verdict, "note": d.assistant.note},
    }


def _choices(result: engine.Result, asked: dict[int, str]) -> dict[int, str]:
    """Only a choice that exists for an asked difference counts; anything else is ignored."""
    good = {}
    for d in result.differences:
        value = asked.get(d.number)
        if d.status == "asked" and value in {"neither", *(str(i) for i in range(1, len(d.candidates) + 1))}:
            good[d.number] = value
    return good


@lru_cache(maxsize=1)
def test_result() -> dict:
    """The first run's counts, as saved then. They are not recounted for the page."""
    saved = json.loads(testrun.FIRST_RUN.read_text())
    return {"line": testrun.line(saved["counts"]), "months": saved["months"], "counts": saved["counts"],
            "wrong_cases": saved["wrong_cases"]}


def view(key: str, run: bool, asked: dict[int, str]) -> dict:
    month = funds.month(key)
    out = {
        "fund": {"key": key, "name": month.fund, "shares_out": words.number(month.shares_out),
                 "month_end": words.day(month.month_end) + f", {month.month_end.year}"},
        "funds": [{"key": k, "name": funds.month(k).fund} for k in funds.KEYS],
        "bank": [_row(x) for x in month.bank], "books": [_row(x) for x in month.books],
        "rule": RULE, "result": None,
    }
    if not run:
        return out
    result = engine.analyse(month, funds.answer(key))
    choices = _choices(result, asked)
    verdict = engine.judge(result, choices)
    out["result"] = {
        "sentence": verdict.sentence, "hold": verdict.hold, "price": engine.dollars(verdict.price),
        "books_price": engine.dollars(result.price), "move": f"{engine.cents(verdict.move)}",
        "differences": [_difference(result, d, choices) for d in result.differences],
        "returned": [f"Bank or books: {words.money(a.amount)} and its return of {words.money(b.amount)} on "
                     f"{words.day(a.date)} cancel and are not a difference." for a, b in result.returned],
        "test": test_result(),
    }
    return out
