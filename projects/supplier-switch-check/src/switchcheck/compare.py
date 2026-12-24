"""One person, two sides: the numbers, the lender's answer, and what moved them."""
from collections.abc import Callable
from datetime import date

from .attributes import Books, Record, calculate, lender_answer, pay_patterns, read_side, sort_uses, weight
from .causes import DEFINITION_CAUSES, compare_books, explain_value, smallest_set
from .definitions import PARTS, blend, choose, digest
from .values import Value, to_json

MOST_ROWS = 400


class Scale:
    """The attributes for every combination of causes, each worked out once and only when asked for."""

    def __init__(self, causes: list[str], at: Callable[[frozenset], dict[str, Value]]):
        self.causes, self._at, self._seen = causes, at, {}

    def __call__(self, switched) -> dict[str, Value]:
        key = frozenset(switched)
        if key not in self._seen:
            self._seen[key] = self._at(key)
        return self._seen[key]

    def moved_by(self, cause: str, name: str) -> bool:
        """Cheap test for the table: does this cause matter alone, or as the last one?"""
        rest = frozenset(self.causes) - {cause}
        return self({cause})[name] != self(())[name] or self(self.causes)[name] != self(rest)[name]


def compare(job: dict) -> dict:
    fetched = date.fromisoformat(job["fetched_on"])
    sides = [job["left"], job["right"]]
    definitions = [choose(s["definition"]) for s in sides]
    books = [sort_uses(read_side(s), d, s["own_transfers"]) for s, d in zip(sides, definitions, strict=True)]
    values = [calculate(b, d, fetched) for b, d in zip(books, definitions, strict=True)]
    scale, rows = (_suppliers if job["mode"] == "suppliers" else _definitions)(books, definitions, sides, fetched)

    rule = job["lender_rule"]
    answers = [lender_answer(v, rule) for v in values]
    names = [n for n in values[0] if n in values[1]]
    moved = [n for n in names if values[0][n] != values[1][n]]
    if answers[0] != answers[1]:
        changed = "answer" if answers[0][0] != answers[1][0] else "reason"
    else:
        changed = "numbers" if moved else "same"

    def explain() -> dict:
        return {n: explain_value(scale.causes, lambda s, n=n: scale(s)[n]) for n in moved}

    different = changed in ("answer", "reason")
    # Shares need every combination of causes, so in a run only people whose answer changed get them; others when opened.
    explained = explain() if different else None
    result = {
        "person": job["person"], "mode": job["mode"],
        "left": _side(sides[0], books[0], definitions[0], values[0], answers[0]),
        "right": _side(sides[1], books[1], definitions[1], values[1], answers[1]),
        "changed": changed, "moved": moved,
        "causes": {c: hit for c in scale.causes if (hit := [n for n in moved if scale.moved_by(c, n)])},
        "answer_causes": smallest_set(scale.causes, lambda s: lender_answer(scale(s), rule) == answers[1]) if different else [],
        "explain": explained,
    }
    reply = {"result": result, "result_hash": digest(result)}
    if job.get("detail"):
        shown = [{"left": _row(a), "right": _row(b), "moves": hit} for a, b, hit in rows(moved) if hit]
        shown.sort(key=lambda r: ((r["left"] or r["right"])["date"], (r["left"] or r["right"])["ref"]))
        reply["detail"] = {"explain": explained if different else explain(), "rows": shown[:MOST_ROWS],
                           "rows_left_out": max(0, len(shown) - MOST_ROWS)}
    return reply


def _suppliers(books, definitions, sides, fetched):
    difference = compare_books(*books)
    definition = definitions[0]
    accounts = {**books[1].accounts, **books[0].accounts}
    scale = Scale(difference.causes, lambda s: calculate(difference.books(s), definition, fetched))

    def brings(r, name):
        return weight(r, name, definition, fetched, accounts)

    def rows(moved):
        for cause, a, b in difference.rows:
            yield a, b, {n: [cause] for n in moved if brings(a, n) != brings(b, n)}
    return scale, rows


def _definitions(books, definitions, sides, fetched):
    left, right = definitions
    raw, own = read_side(sides[0]), sides[0]["own_transfers"]
    causes = [p for p in PARTS if blend(left, right, {p}).data != left.data]
    mixed = {}

    def at(switched) -> tuple:
        if switched not in mixed:
            definition = blend(left, right, switched)
            mixed[switched] = definition, sort_uses(raw, definition, own)
        return mixed[switched]

    scale = Scale(causes, lambda s: calculate(at(s)[1], at(s)[0], fetched))

    def brings(r, name, definition):
        return weight(r, name, definition, fetched, raw.accounts)

    def rows(moved):
        (before, old), (after, new) = at(frozenset()), at(frozenset(causes))

        def moves(i, name, was, switched):
            definition, own_books = at(frozenset(switched))
            return brings(own_books.records[i], name, definition) != was

        for i, (a, b) in enumerate(zip(old.records, new.records, strict=True)):
            hit = {}
            for n in moved:
                was = brings(a, n, before)
                if was != brings(b, n, after):
                    # A record that no single change moves is moved by the smallest set of them that does.
                    hit[n] = [c for c in causes if moves(i, n, was, {c})] or smallest_set(
                        causes, lambda s, n=n, was=was, i=i: moves(i, n, was, s))
            inside = [any(brings(r, n, d) is not None for n in hit) for r, d in ((a, before), (b, after))]
            yield a if inside[0] else None, b if inside[1] else None, hit
    return scale, rows


assert set(PARTS) == set(DEFINITION_CAUSES)


def _side(side: dict, books: Books, definition, values, answer) -> dict:
    return {
        "values": {n: to_json(v) for n, v in values.items()}, "answer": answer[0], "reasons": list(answer[1]),
        "pay_patterns": [{"text": text, "pattern": p, "deposits": len(rows), "why": why}
                         for text, (p, why, rows) in pay_patterns(books, definition).items()],
        "not_proven": sum(r.use == "transfer_not_proven" for r in books.records),
        "counts": side["counts"], "problems": side["problems"], "raw_hash": side["raw_hash"], "rules_hash": side["rules_hash"],
        "definition_version": definition.version, "definition_hash": definition.hash,
    }


def _row(r: Record | None) -> dict | None:
    if r is None:
        return None
    return {"ref": r.ref, "account": r.account, "date": date.fromordinal(r.day).isoformat(), "cents": r.cents,
            "direction": "out" if r.out else "in", "text": r.text, "use": r.use}
