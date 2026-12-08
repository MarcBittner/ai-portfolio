"""Per-visitor credit meter: model calls cost credits, offline drafts are free."""
import threading

START = 30
MAX_VISITORS = 500


class Ledger:
    def __init__(self) -> None:
        self._bal: dict[str, int] = {}
        self._log: dict[str, list[dict]] = {}
        self._lock = threading.Lock()

    def balance(self, visitor: str) -> int:
        with self._lock:
            return self._bal.get(visitor, START)

    def charge(self, visitor: str, amount: int, what: str) -> int:
        with self._lock:
            if visitor not in self._bal and len(self._bal) >= MAX_VISITORS:
                oldest = next(iter(self._bal))
                self._bal.pop(oldest)
                self._log.pop(oldest, None)
            bal = max(0, self._bal.get(visitor, START) - amount)
            self._bal[visitor] = bal
            if amount:
                self._log.setdefault(visitor, []).append({"what": what, "credits": amount, "balance": bal})
                self._log[visitor] = self._log[visitor][-20:]
            return bal

    def history(self, visitor: str) -> list[dict]:
        with self._lock:
            return list(self._log.get(visitor, []))
