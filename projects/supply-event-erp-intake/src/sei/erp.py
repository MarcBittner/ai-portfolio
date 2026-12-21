from __future__ import annotations


class ErpUnavailable(Exception):
    pass


class ErpReplyLost(Exception):
    pass


class SimulatedErp:
    """Stand-in for a customer ERP: idempotent on the transaction key, can be taken down, can lose a reply."""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.outage = False
        self.lose_next_reply = False
        self.transactions: dict[str, dict] = {}
        self.create_count: dict[str, int] = {}
        self.calls = 0

    def post(self, key: str, stream: str, delta: int) -> dict:
        self.calls += 1
        if self.outage:
            raise ErpUnavailable("ERP returned 503")
        if key not in self.transactions:
            self.transactions[key] = {"txn_key": key, "stream": stream, "delta": delta, "doc_no": f"MM-{len(self.transactions) + 1:05d}"}
            self.create_count[key] = 1
            if self.lose_next_reply:
                self.lose_next_reply = False
                raise ErpReplyLost("ERP saved the transaction but the reply never arrived")
        return self.transactions[key]

    def on_hand(self) -> dict[str, int]:
        out: dict[str, int] = {}
        for t in self.transactions.values():
            out[t["stream"]] = out.get(t["stream"], 0) + t["delta"]
        return out

    def duplicates(self) -> int:
        return sum(n - 1 for n in self.create_count.values() if n > 1)
