from dataclasses import dataclass, field

ACCOUNTS = ("client", "fx_position", "fx_counterparty", "partner_payable", "fee_revenue")


class LedgerError(ValueError):
    pass


@dataclass
class Ledger:
    entries: list[dict] = field(default_factory=list)
    txns: dict[str, dict] = field(default_factory=dict)

    def post(self, txn_id: str, memo: str, lines: list[tuple[str, str, int]], reverses: str | None = None) -> dict:
        if txn_id in self.txns:
            raise LedgerError(f"transaction {txn_id} already posted")
        per_ccy: dict[str, int] = {}
        for _account, ccy, amount in lines:
            if not isinstance(amount, int):
                raise LedgerError("amounts are integer minor units")
            per_ccy[ccy] = per_ccy.get(ccy, 0) + amount
        unbalanced = {c: s for c, s in per_ccy.items() if s != 0}
        if unbalanced:
            raise LedgerError(f"unbalanced per currency: {unbalanced}")
        seq = len(self.entries)
        rows = [{"seq": seq + i, "txn": txn_id, "account": a, "ccy": c, "amount": amt} for i, (a, c, amt) in enumerate(lines)]
        self.entries.extend(rows)
        txn = {"id": txn_id, "memo": memo, "reverses": reverses, "lines": len(rows)}
        self.txns[txn_id] = txn
        return txn

    def reverse(self, txn_id: str, memo: str) -> dict:
        rid = f"rev_{txn_id}"
        if txn_id not in self.txns:
            raise LedgerError(f"unknown transaction {txn_id}")
        if rid in self.txns:
            return self.txns[rid]
        lines = [(e["account"], e["ccy"], -e["amount"]) for e in self.entries if e["txn"] == txn_id]
        return self.post(rid, memo, lines, reverses=txn_id)

    def balances(self) -> dict[str, dict[str, int]]:
        out: dict[str, dict[str, int]] = {}
        for e in self.entries:
            out.setdefault(e["account"], {}).setdefault(e["ccy"], 0)
            out[e["account"]][e["ccy"]] += e["amount"]
        return out

    def trial_balance(self) -> dict[str, int]:
        t: dict[str, int] = {}
        for e in self.entries:
            t[e["ccy"]] = t.get(e["ccy"], 0) + e["amount"]
        return t
