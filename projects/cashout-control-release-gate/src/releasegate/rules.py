"""The rule language: a short list of signals, three operators, two actions. Nothing else can run."""
from typing import Literal

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

PAY, VERIFY, BLOCK = 0, 1, 2
ACTIONS = {"verify": VERIFY, "block": BLOCK}
ACTION_WORDS = {"verify": "Ask for an ID check", "block": "Refuse the cash-out"}

# name -> (label, kind, lowest, highest)
SIGNALS = {
    "accounts_on_device": ("Accounts on this phone", "number", 1, 10_000),
    "networks_on_device": ("Networks this phone has used", "number", 1, 10_000),
    "accounts_on_payout": ("Accounts using this payout handle", "number", 1, 10_000),
    "account_age_days": ("Account age in days", "number", 0, 10_000),
    "minutes_to_complete": ("Minutes from offer click to postback", "number", 0, 100_000),
    "offer_share": ("Share of balance from offers, %", "number", 0, 100),
    "amount": ("Cash-out amount, $", "number", 0, 10_000),
    "emulator": ("Runs in an emulator", "flag", 0, 1),
    "vpn": ("On a VPN or data centre address", "flag", 0, 1),
    "partner": ("Offer partner", "text", 0, 0),
}
NUMERIC = [s for s, spec in SIGNALS.items() if spec[1] == "number"]


class Condition(BaseModel):
    model_config = ConfigDict(extra="forbid")
    signal: str
    op: Literal[">=", "<=", "is"]
    value: bool | float | str

    @model_validator(mode="after")
    def fits_the_signal(self):
        if self.signal not in SIGNALS:
            raise ValueError(f"unknown signal: {self.signal[:40]}")
        label, kind, low, high = SIGNALS[self.signal]
        if (self.op == "is") == (kind == "number"):
            raise ValueError(f"{label} cannot be compared with {self.op}")
        if kind == "number" and (isinstance(self.value, (bool, str)) or not low <= self.value <= high):
            raise ValueError(f"{label} needs a number from {low} to {high}")
        if kind == "flag" and not isinstance(self.value, bool):
            raise ValueError(f"{label} needs yes or no")
        if kind == "text" and not (isinstance(self.value, str) and 0 < len(self.value.strip()) <= 24):
            raise ValueError(f"{label} needs a name of 1 to 24 characters")
        return self

    def text(self) -> str:
        label, kind, *_ = SIGNALS[self.signal]
        if kind == "flag":
            return label if self.value else f"Not: {label.lower()}"
        if kind == "text":
            return f"{label} is {self.value}"
        return f"{label} {'at least' if self.op == '>=' else 'at most'} {self.value:g}"


class Rule(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(pattern=r"^[A-Z][0-9]{1,2}$")
    name: str = Field(max_length=60)
    action: Literal["verify", "block"]
    conditions: list[Condition] = Field(min_length=1, max_length=5)

    @field_validator("name")
    @classmethod
    def not_blank(cls, name: str) -> str:
        if not name.strip():
            raise ValueError("The rule needs a name of 1 to 60 characters")
        return name

    def text(self) -> str:
        return f"{ACTION_WORDS[self.action]} when: " + "; ".join(c.text() for c in self.conditions)


def matches(rule: Rule, frame) -> np.ndarray:
    hit = np.ones(len(frame), dtype=bool)
    for c in rule.conditions:
        column = frame.signal(c.signal)
        hit &= column >= c.value if c.op == ">=" else column <= c.value if c.op == "<=" else column == c.value
    return hit


def decide(policy: list[Rule], frame) -> np.ndarray:
    """The strictest action among the rules that match."""
    result = np.zeros(len(frame), dtype=np.int8)
    for rule in policy:
        np.maximum(result, np.where(matches(rule, frame), ACTIONS[rule.action], PAY), out=result, casting="unsafe")
    return result


def with_rule(policy: list[Rule], rule: Rule) -> list[Rule]:
    if any(r.id == rule.id for r in policy):
        return [rule if r.id == rule.id else r for r in policy]
    return [*policy, rule]


def without_rule(policy: list[Rule], rule_id: str) -> list[Rule]:
    return [r for r in policy if r.id != rule_id]
