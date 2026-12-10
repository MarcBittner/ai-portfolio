import threading
from dataclasses import replace

from . import forecast, notes
from .data import BY_SKU, ITEMS

REASONS = ("recent sell-through", "promotion changed", "quality at receiving",
           "supplier constraint", "store feedback", "other")


class Refused(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


class Desk:
    """One buyer's morning: proposals, applied notes, decisions and the log."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.adjust = {i.sku: forecast.Adjust() for i in ITEMS}
        self.decisions: dict[str, dict] = {}
        self.log: list[dict] = []

    def _record(self, kind: str, sku: str, text: str) -> None:
        self.log.append({"n": len(self.log) + 1, "kind": kind, "sku": sku, "text": text})

    def line(self, sku: str) -> dict:
        if sku not in BY_SKU:
            raise Refused("unknown", "No such product.")
        return {**forecast.propose(sku, self.adjust[sku]), "decision": self.decisions.get(sku)}

    def state(self) -> dict:
        lines = [self.line(i.sku) for i in ITEMS]
        order = {"hold": 0, "review": 1, "ok": 2}
        lines.sort(key=lambda x: order[x["status"]])
        return {"lines": lines, "log": self.log[-30:], "reasons": REASONS}

    def decide(self, sku: str, qty: int, reason: str = "", accept_waste: bool = False) -> dict:
        with self.lock:
            line = self.line(sku)
            if line["status"] == "hold":
                raise Refused("held", "This line is on hold. Confirm the inventory count first.")
            changed = qty != line["proposed"]
            if changed and reason not in REASONS:
                raise Refused("reason", "Say why you are changing the proposal.")
            room = max(0, line["sellable_limit"] - line["on_hand"] - line["inbound"])
            if qty > room and not accept_waste:
                raise Refused(
                    "waste",
                    f"Only {room} more cases can sell within shelf life; {qty} risks waste. "
                    "Send it again to accept that risk.")
            self.decisions[sku] = {"qty": qty, "proposed": line["proposed"],
                                   "reason": reason if changed else ""}
            what = f"accepted {qty}"
            if changed:
                what = f"changed {line['proposed']} to {qty}: {reason}"
            if qty > room:
                what += " (waste risk accepted)"
            self._record("override" if changed else "accept", sku, what)
            return self.decisions[sku]

    def accept_clean(self) -> int:
        ok = [x for x in self.state()["lines"] if x["status"] == "ok" and not x["decision"]]
        for x in ok:
            self.decide(x["sku"], x["proposed"])
        return len(ok)

    def apply(self, sku: str, kind: str, value: int, note: str) -> dict:
        with self.lock:
            self.line(sku)
            try:
                notes.check({"sku": sku, "kind": kind, "value": value}, note)
            except notes.Rejected as e:
                raise Refused("note", str(e)) from e
            self.adjust[sku] = replace(self.adjust[sku], **{kind: value})
            self.decisions.pop(sku, None)
            self._record("note", sku, f'{kind} = {value} from note "{note}"')
            return self.line(sku)

    def confirm_count(self, sku: str, cases: int) -> dict:
        with self.lock:
            self.line(sku)
            self.adjust[sku] = replace(self.adjust[sku], on_hand=cases)
            self.decisions.pop(sku, None)
            self._record("count", sku, f"count confirmed at {cases} cases")
            return self.line(sku)

    def score(self) -> dict:
        """The next few days, played twice: the system's order and the buyer's."""
        rows = []
        for sku, d in self.decisions.items():
            delay = self.adjust[sku].delay_days
            rows.append({"sku": sku, "proposed": d["proposed"], "ordered": d["qty"],
                         "system": forecast.outcome(sku, d["proposed"], delay),
                         "buyer": forecast.outcome(sku, d["qty"], delay)})
        total = {who: {k: sum(r[who][k] for r in rows) for k in ("short", "waste")}
                 for who in ("system", "buyer")}
        return {"rows": rows, "total": total}
