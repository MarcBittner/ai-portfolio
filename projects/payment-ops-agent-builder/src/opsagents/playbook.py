"""A playbook is what an ops team writes: which lookups to run, ordered rules, and an approval limit."""

from __future__ import annotations

from pydantic import BaseModel, Field, model_validator

from .connectors import TOOLS

LIMIT_CEILING = 500.0

# outcome: (label, system written to, operation, moves money, always needs a person)
OUTCOMES: dict[str, tuple[str, str | None, str | None, bool, bool]] = {
    "refund_duplicate": ("Refund the duplicate charge", "Processor", "refund", True, False),
    "explain_hold": ("Explain the card hold", "Support desk", "reply", False, False),
    "explain_refund_timing": ("Explain refund timing", "Support desk", "reply", False, False),
    "matched": ("Matched, close it", "Ledger", "close_break", False, False),
    "post_fee": ("Post the processor fee", "Ledger", "post_fee_entry", True, False),
    "wait_in_transit": ("Wait, money in transit", None, None, False, False),
    "block_card": ("Block the card", "Processor", "block_card", False, True),
    "release_payment": ("Release the payment", "Processor", "release_payment", True, False),
    "approve_merchant": ("Approve the merchant", "Data warehouse", "approve_merchant", False, True),
    "decline_merchant": ("Decline the merchant", "Data warehouse", "decline_merchant", False, True),
    "escalate": ("Hand to a person", None, None, False, False),
}

OPS = ("is", "at least", "less than")


class Condition(BaseModel):
    fact: str
    op: str
    value: str = Field(max_length=40)

    @model_validator(mode="after")
    def known(self):
        if not any(self.fact in t.facts for t in TOOLS.values()):
            raise ValueError(f"unknown fact {self.fact}")
        if self.op not in OPS:
            raise ValueError(f"unknown comparison {self.op}")
        if self.op != "is":
            float(self.value)
        return self


class Rule(BaseModel):
    when: list[Condition] = Field(min_length=1, max_length=3)
    then: str

    @model_validator(mode="after")
    def known(self):
        if self.then not in OUTCOMES:
            raise ValueError(f"unknown outcome {self.then}")
        return self


class Playbook(BaseModel):
    lookups: list[str] = Field(min_length=1, max_length=8)
    rules: list[Rule] = Field(max_length=12)
    approval_limit: float = Field(ge=0, le=LIMIT_CEILING)

    @model_validator(mode="after")
    def known(self):
        for name in self.lookups:
            if name not in TOOLS:
                raise ValueError(f"unknown tool {name}")
        return self


def _rule(then: str, *when: tuple[str, str, str]) -> Rule:
    return Rule(when=[Condition(fact=f, op=o, value=v) for f, o, v in when], then=then)


WORKFLOWS: dict[str, dict] = {
    "investigation": {
        "label": "Payment investigation",
        "goal": "A customer says a payment went wrong. Find out what happened and fix or explain it.",
        "available": ["support.read_ticket", "processor.find_charges", "ledger.find_entries",
                      "warehouse.customer_history"],
        "outcomes": ["refund_duplicate", "explain_hold", "explain_refund_timing", "escalate"],
        "start": Playbook(
            lookups=["support.read_ticket", "processor.find_charges", "ledger.find_entries"],
            rules=[
                _rule("refund_duplicate", ("claim", "is", "charged_twice")),
                _rule("explain_refund_timing", ("refunds_issued", "at least", "1")),
            ],
            approval_limit=100,
        ),
    },
    "reconciliation": {
        "label": "Reconciliation",
        "goal": "A payout does not line up across the processor, the ledger and the bank.",
        "available": ["processor.get_payout", "ledger.find_entries", "bank.find_statement_line"],
        "outcomes": ["matched", "post_fee", "wait_in_transit", "escalate"],
        "start": Playbook(
            lookups=["processor.get_payout", "ledger.find_entries", "bank.find_statement_line"],
            rules=[
                _rule("wait_in_transit", ("bank_line_found", "is", "no"), ("payout_status", "is", "in_transit")),
                _rule("matched", ("bank_line_found", "is", "yes"), ("difference", "is", "0")),
                _rule("post_fee", ("difference_equals_fee", "is", "yes")),
            ],
            approval_limit=200,
        ),
    },
    "fraud": {
        "label": "Fraud review",
        "goal": "A payment was flagged. Release it, block the card, or hand it to a reviewer.",
        "available": ["warehouse.velocity", "warehouse.customer_history", "processor.risk_signals"],
        "outcomes": ["block_card", "release_payment", "escalate"],
        "start": Playbook(
            lookups=["warehouse.velocity", "warehouse.customer_history", "processor.risk_signals"],
            rules=[
                _rule("block_card", ("distinct_cards", "at least", "4")),
                _rule("release_payment", ("account_age_days", "at least", "365"),
                      ("attempts_last_hour", "less than", "3"), ("address_check", "is", "pass")),
            ],
            approval_limit=250,
        ),
    },
    "underwriting": {
        "label": "Underwriting",
        "goal": "A merchant has applied for card processing. Recommend a decision; a person signs it.",
        "available": ["warehouse.application", "bank.account_summary"],
        "outcomes": ["approve_merchant", "decline_merchant", "escalate"],
        "start": Playbook(
            lookups=["warehouse.application", "bank.account_summary"],
            rules=[
                _rule("decline_merchant", ("chargeback_rate", "at least", "1")),
                _rule("approve_merchant", ("months_trading", "at least", "12"), ("bounced_debits", "less than", "2")),
            ],
            approval_limit=0,
        ),
    },
}
