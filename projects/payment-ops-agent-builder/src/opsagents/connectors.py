"""The five customer systems, as tools an agent can call. Data is invented and held in memory per visitor.

A read tool returns (facts, evidence line). A write tool records once per case, so a repeated approval cannot pay twice.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass

from .seed import RECORDS


@dataclass(frozen=True)
class Tool:
    name: str
    system: str
    reads: str
    facts: tuple[str, ...]


TOOLS: dict[str, Tool] = {
    t.name: t
    for t in (
        Tool("support.read_ticket", "Support desk", "the customer's message", ("claim",)),
        Tool("processor.find_charges", "Processor", "charges, holds and refunds",
             ("captured_charges", "open_authorizations", "refunds_issued")),
        Tool("processor.get_payout", "Processor", "the payout and its fee", ("payout_status", "processor_fee")),
        Tool("processor.risk_signals", "Processor", "card checks on this payment",
             ("address_check", "country_mismatch")),
        Tool("ledger.find_entries", "Ledger", "what the books expect", ("ledger_expected",)),
        Tool("bank.find_statement_line", "Bank", "the statement line",
             ("bank_line_found", "difference", "difference_equals_fee")),
        Tool("bank.account_summary", "Bank", "balances and bounced debits", ("bounced_debits",)),
        Tool("warehouse.customer_history", "Data warehouse", "past refunds and account age",
             ("prior_refunds", "account_age_days")),
        Tool("warehouse.velocity", "Data warehouse", "recent attempts on this account",
             ("attempts_last_hour", "distinct_cards")),
        Tool("warehouse.application", "Data warehouse", "the merchant application",
             ("months_trading", "chargeback_rate")),
    )
}


class Systems:
    def __init__(self) -> None:
        self.records = copy.deepcopy(RECORDS)
        self.writes: list[dict] = []

    def read(self, tool: str, case_id: str) -> tuple[dict, str]:
        record = self.records.get(case_id, {}).get(tool)
        if record is None:
            raise LookupError(f"{tool} has no record for {case_id}")
        return dict(record["facts"]), record["evidence"]

    def write(self, system: str, operation: str, case_id: str, amount: float | None) -> dict:
        key = f"{case_id}:{operation}"
        for entry in self.writes:
            if entry["idempotency_key"] == key:
                return entry
        entry = {"system": system, "operation": operation, "case_id": case_id,
                 "amount": amount, "idempotency_key": key}
        self.writes.append(entry)
        return entry
