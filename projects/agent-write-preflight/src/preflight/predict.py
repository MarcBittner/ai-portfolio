"""The prediction for one write on one instance, and its comparison with what the sandbox saw."""
import time
from collections import Counter

from .conditions import ANY, Row
from .rules import RuleBook
from .walk import Effect, Reader, Unread, Walk


class Prediction:
    def __init__(self, walk: Walk, happens: bool, ms: float):
        self.effects: list[Effect] = list(walk.effects.values())
        self.unread: list[Unread] = list(walk.unread.values())
        self.happens, self.reads, self.ms = happens, walk.reads, ms
        self.changes = True  # False when every value sent is already there

    @property
    def outward(self) -> list[Effect]:
        return [e for e in self.effects if e.kind in ("insert", "update", "delete", "email", "rest", "loop")]

    @property
    def records(self) -> list[Effect]:
        return [e for e in self.effects if e.kind in ("insert", "update", "delete")]

    @property
    def people(self) -> list[str]:
        return sorted({p for e in self.effects if e.kind == "email" for p in e.people or []})

    @property
    def unknown_people(self) -> bool:
        return any(e.kind == "email" and e.people is None for e in self.effects)

    @property
    def stops(self) -> list[Effect]:
        return [e for e in self.effects if e.kind == "abort" and e.certain and not self.happens]


def predict(book: RuleBook, reader: Reader, table: str, op: str, record: dict | None, values: dict,
            user: str | None) -> Prediction:
    start = time.perf_counter()
    walk = Walk(book, reader, user)
    prev = walk.row(table, record) if record else None
    sent = {k: v for k, v in values.items() if prev is None or v != prev.one(k)}
    happens = True
    if sent:
        cur = (prev or Row({"sys_id": ANY})).write(sent)
        happens = walk.write(table, op, cur, prev, True)
        walk.finish()
    prediction = Prediction(walk, happens, (time.perf_counter() - start) * 1000)
    prediction.changes = bool(sent) or op == "insert"
    return prediction


NAMES = {"insert": "records created", "update": "records changed", "delete": "records deleted", "email": "e-mails",
         "rest": "calls to other systems", "field": "fields the rules change on this record",
         "abort": "writes stopped"}


def _happened(e: dict) -> tuple:
    if e["kind"] == "rest":
        return ("rest", e["rule"])
    if e["kind"] == "insert":
        return ("insert", e["table"])
    return (e["kind"], e["name"] if e["kind"] in ("email", "abort", "field") else e["table"], e["sys_id"])


def compare(prediction: Prediction, observed: list[dict]) -> dict:
    """Every effect that happened must have been predicted or come from a rule listed under "could not read"."""
    expected: dict[tuple, list[Effect]] = {}
    for e in prediction.effects:
        expected.setdefault(e.key()[:2] if e.kind in ("rest", "insert") else e.key()[:3], []).append(e)
    blind = {u.rule for u in prediction.unread if u.rule}
    chain_lost = any(not u.rule or u.why == "the chain does not settle" for u in prediction.unread)
    surprises, excused, seen = [], [], set()
    for e in observed:
        key = _happened(e)
        found = expected.get(key) or (expected.get((*key[:2], None)) if len(key) == 3 else None)
        if found and e["kind"] == "email" and all(f.people is not None for f in found) and \
                not set(e["people"]) <= {p for f in found for p in f.people}:
            found = None
        if found:
            seen.update(f.key() for f in found)
        elif chain_lost or blind & set(e["stack"]):
            excused.append(e)
        else:
            surprises.append(e)
    happened = Counter(e["kind"] for e in observed)
    sure = Counter(e.kind for e in prediction.effects if e.certain)
    most = Counter(e.kind for e in prediction.effects)
    rows = [{"kind": k, "what": what, "predicted": sure[k], "at_most": most[k], "happened": happened[k]}
            for k, what in NAMES.items() if most[k] or happened[k]]
    return {"rows": rows, "surprises": surprises, "excused": excused,
            "not_seen": [f"{e.kind} {e.name or e.table} {e.label}".strip() for e in prediction.effects
                         if e.certain and e.kind != "loop" and e.key() not in seen]}
