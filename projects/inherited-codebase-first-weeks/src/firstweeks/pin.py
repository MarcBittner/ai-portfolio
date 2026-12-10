"""Pin, then change. Records what a billing rule does today, runs each proposed change over the same
inputs, and blocks any change that alters a result the request did not ask to alter."""
from __future__ import annotations

import inspect
import itertools
from collections.abc import Callable
from dataclasses import dataclass


def late_fee(cents: int, days_late: int, due_on_weekend: bool, first_time: bool) -> int:
    if due_on_weekend:
        days_late -= 2
    if days_late <= 0:
        return 0
    return min(cents * 15 // 1000 * ((days_late + 29) // 30), 5000)


def late_fee_waiver(cents: int, days_late: int, due_on_weekend: bool, first_time: bool) -> int:
    if due_on_weekend:
        days_late -= 2
    if days_late <= 0 or first_time:
        return 0
    return min(cents * 15 // 1000 * ((days_late + 29) // 30), 5000)


def late_fee_tidied(cents: int, days_late: int, due_on_weekend: bool, first_time: bool) -> int:
    if due_on_weekend:
        days_late -= 2
    if days_late <= 0 or first_time:
        return 0
    months = (days_late + 29) // 30
    return min(round(cents * 0.015) * months, 5000)


def late_fee_simplified(cents: int, days_late: int, due_on_weekend: bool, first_time: bool) -> int:
    if days_late <= 0 or first_time:
        return 0
    return min(cents * 15 // 1000 * ((days_late + 29) // 30), 5000)


def rush_price(cents: int, days_notice: int, remake: bool, lab_fault: bool) -> int:
    if days_notice < 3:
        cents += cents * 35 // 100
    if remake and not lab_fault:
        cents //= 2
    return cents


def rush_price_waiver(cents: int, days_notice: int, remake: bool, lab_fault: bool) -> int:
    if days_notice < 3 and not (remake and lab_fault):
        cents += cents * 35 // 100
    if remake and not lab_fault:
        cents //= 2
    return cents


def rush_price_tidied(cents: int, days_notice: int, remake: bool, lab_fault: bool) -> int:
    if days_notice <= 3 and not (remake and lab_fault):
        cents += cents * 35 // 100
    if remake and not lab_fault:
        cents //= 2
    return cents


def rush_price_simplified(cents: int, days_notice: int, remake: bool, lab_fault: bool) -> int:
    if remake:
        return cents if lab_fault else cents // 2
    if days_notice < 3:
        cents += cents * 35 // 100
    return cents


def prorate(cents: int, days_used: int, month_days: int, leaving: bool) -> int:
    return cents


def prorate_leaving(cents: int, days_used: int, month_days: int, leaving: bool) -> int:
    if not leaving:
        return cents
    return cents * days_used // month_days


def prorate_tidied(cents: int, days_used: int, month_days: int, leaving: bool) -> int:
    if not leaving:
        return cents
    return cents * days_used // 30


def prorate_simplified(cents: int, days_used: int, month_days: int, leaving: bool) -> int:
    return cents * days_used // month_days


@dataclass
class Rule:
    request: str
    today: Callable[..., int]
    inputs: list[tuple]
    expected: Callable[..., int]
    patches: dict[str, tuple[str, Callable[..., int]]]


def _waived_fee(cents, days, weekend, first):
    return 0 if first else late_fee(cents, days, weekend, first)


def _no_rush_on_our_remake(cents, notice, remake, fault):
    return cents if remake and fault else rush_price(cents, notice, remake, fault)


def _prorated(cents, used, month, leaving):
    return cents * used // month if leaving else cents


RULES = {
    "kennel": Rule(
        "Waive the late fee on a customer's first late invoice", late_fee,
        list(itertools.product((1999, 4550, 12000, 480000), (0, 1, 2, 3, 30, 31, 95), (False, True), (False, True))),
        _waived_fee,
        {"a": ("Adds the waiver and nothing else", late_fee_waiver),
         "b": ("Adds the waiver and tidies the rounding", late_fee_tidied),
         "c": ("Adds the waiver and removes the odd weekend branch", late_fee_simplified)}),
    "dentallab": Rule(
        "No rush surcharge on remakes that are the lab's fault", rush_price,
        list(itertools.product((8900, 15001, 42000), (0, 2, 3, 4, 10), (False, True), (False, True))),
        _no_rush_on_our_remake,
        {"a": ("Adds the exception and nothing else", rush_price_waiver),
         "b": ("Adds the exception and tidies the day comparison", rush_price_tidied),
         "c": ("Handles every remake in one early return", rush_price_simplified)}),
    "marina": Rule(
        "Prorate a boat that leaves mid-month", prorate,
        list(itertools.product((30000, 47500, 91000), (1, 14, 28, 30, 31), (28, 30, 31), (False, True))),
        _prorated,
        {"a": ("Prorates departing boats only", prorate_leaving),
         "b": ("Prorates on a flat 30-day month", prorate_tidied),
         "c": ("Prorates every invoice", prorate_simplified)}),
}

ARGS = {k: list(inspect.signature(r.today).parameters) for k, r in RULES.items()}


def check(company: str, fn: Callable[..., int]) -> dict:
    rule = RULES[company]
    intended, unasked, missed = 0, [], 0
    for args in rule.inputs:
        before, after, want = rule.today(*args), fn(*args), rule.expected(*args)
        if after == want:
            intended += want != before
        elif want != before:
            missed += 1
        else:
            unasked.append({"input": dict(zip(ARGS[company], args, strict=True)), "today": before, "patched": after})
    ok = not unasked and not missed and intended > 0
    return {"verdict": "ship" if ok else "blocked", "recorded": len(rule.inputs), "intended_changes": intended,
            "unasked_changes": len(unasked), "missed_changes": missed, "examples": unasked[:3]}


def review(company: str, patch: str) -> dict:
    title, fn = RULES[company].patches[patch]
    return {"patch": patch, "title": title, "source": inspect.getsource(fn), **check(company, fn)}
