from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

FIELDS = {
    "customer": "Customer", "plan": "Plan", "seats": "Seats", "term_months": "Term, months", "annual_value": "Annual value, $",
    "start_date": "Contract start", "go_live": "Go-live date", "contact": "Main contact",
}
FieldName = Literal["customer", "plan", "seats", "term_months", "annual_value", "start_date", "go_live", "contact"]
Value = str | int


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Doc(Strict):
    id: str = Field(min_length=1, max_length=20)
    name: str = Field(min_length=1, max_length=80)
    text: str = Field(max_length=12_000)


class Claim(Strict):
    """One fact with the words that prove it."""
    field: FieldName | Literal["promise"]
    value: Value
    doc: str = Field(max_length=20)
    quote: str = Field(max_length=400)


class Entry(Strict):
    """One write to one system. It is stored as 'sent' before the call is made."""
    step: str = Field(max_length=20)
    key: str = Field(max_length=80)
    state: Literal["sent", "unknown", "done", "refused"]
    payload: dict
    note: str = Field(default="", max_length=400)
    tries: int = 1


class Systems(Strict):
    deal: dict
    deal_version: int = 1
    projects: list[dict] = Field(default=[], max_length=20)
    subscriptions: list[dict] = Field(default=[], max_length=20)
    drafts: list[dict] = Field(default=[], max_length=20)


FAULTS = {
    "saved_then_timeout": "The onboarding tool saves the project, then times out",
    "timeout_before_save": "The onboarding tool times out before it saves",
    "crash_after_billing": "The agent crashes right after it calls billing",
    "colleague_edits_deal": "A colleague changes the seats in the CRM first",
    "none": "Nothing goes wrong",
}


class Case(Strict):
    id: str = Field(min_length=1, max_length=40)
    docs: list[Doc] = Field(min_length=1, max_length=6)
    claims: list[Claim] = Field(default=[], max_length=80)
    read_by: str = Field(default="", max_length=80)
    dropped: list[str] = Field(default=[], max_length=40)
    sent_to_model: str = Field(default="", max_length=200_000)
    picks: dict[str, Value] = Field(default={}, max_length=20)
    promises: dict[str, Literal["keep", "refuse"]] = Field(default={}, max_length=80)
    approved: str = Field(default="", max_length=64)
    approver: str = Field(default="", max_length=60)
    fault: Literal["saved_then_timeout", "timeout_before_save", "crash_after_billing", "colleague_edits_deal", "none"] = (
        "saved_then_timeout")
    fault_used: bool = False
    seen_version: int = 0
    systems: Systems = Systems(deal={})
    ledger: list[Entry] = Field(default=[], max_length=20)
    log: list[str] = Field(default=[], max_length=200)
    plain: dict[str, int] = Field(default={}, max_length=10)  # what a script without keys would have left behind
