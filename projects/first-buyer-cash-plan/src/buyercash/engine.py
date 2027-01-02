"""Which kind of buyer to chase first: the interview marks, the 27 timing cases and the rule that picks."""

import json
from dataclasses import dataclass
from itertools import product
from pathlib import Path

TIMES = ("early", "usual", "late")
CASES = tuple(product(TIMES, repeat=3))  # signature, trial finished, yearly license
USUAL = ("usual", "usual", "usual")
LATE = ("late", "late", "late")
MARKS = ("budget", "signer", "by", "result")
SAMPLE = Path(__file__).parent / "sample"


@dataclass
class Data:
    interviews: list
    assumptions: dict


@dataclass
class Buyer:
    office: str
    ids: list
    by_month: int


@dataclass
class Month:
    month: int
    money_in: int
    money_out: int
    cash: int


@dataclass
class Run:
    months: list
    signed: list
    trials: list
    lost: int
    first_payment: int | None
    sales: int
    cash_needed: int
    lasts: bool
    runs_out: int | None
    carries: int | None


@dataclass
class Row:
    kind: str
    interviews: int
    said_yes: int
    real: int
    usual: Run
    lasts: int


@dataclass
class Gap:
    kind: str
    dollars: int
    month: int


@dataclass
class Plan:
    price: int
    rows: list
    verdict: str  # "sell", "close" or "none"
    choice: str | None
    rivals: list
    gap: Gap | None
    question: str


class SplitRefused(ValueError):
    pass


def load() -> Data:
    return Data(*(json.loads((SAMPLE / f"{name}.json").read_text()) for name in ("interviews", "assumptions")))


def month_index(data: Data, text: str) -> int:
    """Plan month of "YYYY-MM"; the first month of the plan is 1."""
    year, month = map(int, text.split("-"))
    first_year, first_month = map(int, data.assumptions["first_month"].split("-"))
    return (year - first_year) * 12 + month - first_month + 1


def calendar(data: Data, month: int) -> tuple[int, int]:
    first_year, first_month = map(int, data.assumptions["first_month"].split("-"))
    years, zero_based = divmod(first_month - 1 + month - 1, 12)
    return first_year + years, zero_based + 1


def buyers(data: Data, kind: str, price: int) -> list[Buyer]:
    """An office is one buyer. It counts when its notes hold all four marks and both limits reach the price."""
    offices: dict[str, list] = {}
    for interview in sorted(data.interviews, key=lambda i: i["id"]):
        if interview["kind"] == kind:
            offices.setdefault(interview["office"], []).append(interview)
    found = []
    for office, notes in offices.items():
        holding = {mark: [n for n in notes if n["marks"][mark]] for mark in MARKS}
        if not all(holding.values()):
            continue
        if max(n["budget"] for n in holding["budget"]) < price:
            continue
        if max(n["signer_limit"] for n in holding["signer"]) < price:
            continue
        by_month = max(month_index(data, n["by"]) for n in holding["by"])
        found.append(Buyer(office, [n["id"] for n in notes], by_month))
    return found


def check_purchases(total: int, parts: list[int], limit: int) -> None:
    if total > limit and len(parts) > 1 and all(part <= limit for part in parts):
        raise SplitRefused(
            f"One requirement of ${total:,} may not be cut into {len(parts)} purchases "
            f"to stay under the ${limit:,} line."
        )


def run(data: Data, kind: str, price: int, case: tuple) -> Run:
    a = data.assumptions
    k = a["kinds"][kind]
    last = a["months"]
    sign_time, trial_time, license_time = (TIMES.index(t) for t in case)
    money_in = [0] * (last + 1)
    money_out = [0] + [a["team_cost_month"]] * last

    def pay(book: list, month: int, amount: float) -> None:
        if month <= last:
            book[month] += round(amount)

    for month in range(1, k["setup_months"] + 1):
        pay(money_out, month, k["setup_cost"] / k["setup_months"])

    ready = k["sign"][sign_time]
    limit = a["quick_purchase_limit"]
    if k["quick_purchase_rule"] and price > limit:
        ready += a["longer_way_extra_months"]
    follow_on = kind != "office" or (
        a["office_prototype_competed"] and a["office_prototype_finished_successfully"]
    )
    free = [1] * a["trials_at_once"]
    signed, trials, lost = [], [], 0

    for buyer in buyers(data, kind, price):
        slot = free.index(min(free))
        sign = max(ready, free[slot])
        year, month = calendar(data, sign)
        if k["government"] and case[0] == "late" and month >= 10:
            sign += 12 - month + a["late_budget_waits_until_month"]
        if sign > min(buyer.by_month, last):
            lost += 1
            continue
        if k["government"]:
            check_purchases(price, [price], limit)
        end = sign + k["trial"][trial_time] - 1
        free[slot] = end + 1
        signed.append(sign)
        trials.append((sign, end))
        for month in range(sign, end + 1):
            pay(money_out, month, a["trial_cost_month"])
        paid_after = k["trial_paid_after"]
        pay(money_in, sign if paid_after is None else end + paid_after, price)
        if not follow_on:
            continue

        start = end + 1 + k["license"][license_time]
        for month in range(start, last + 1):
            share = 1 if month < start + 12 else k["stay_second_year"]
            pay(money_out, month, a["license_support_month"] * share)
            if k["license_paid"] == "monthly" and month > start:
                share = 1 if month <= start + 12 else k["stay_second_year"]
                pay(money_in, month, k["license_year"] / 12 * share)
        if k["license_paid"] != "monthly":
            delay = 2 if k["license_paid"] == "ahead_60_days" else 0
            for year_number, anniversary in enumerate(range(start, last + 1, 12)):
                share = 1 if year_number == 0 else k["stay_second_year"]
                pay(money_in, anniversary + delay, k["license_year"] * share)

    months, cash = [], a["cash"]
    for month in range(1, last + 1):
        cash += money_in[month] - money_out[month]
        months.append(Month(month, money_in[month], money_out[month], cash))
    lowest = min(m.cash for m in months)
    return Run(
        months=months,
        signed=signed,
        trials=trials,
        lost=lost,
        first_payment=next((m.month for m in months if m.money_in), None),
        sales=sum(money_in),
        cash_needed=max(0, a["cash"] - lowest),
        lasts=lowest >= 0,
        runs_out=next((m.month for m in months if m.cash < 0), None),
        carries=_carries(money_in, money_out, last),
    )


def _carries(money_in: list, money_out: list, last: int) -> int | None:
    """First month from which every 12-month window to the end takes in at least what it spends."""
    found = None
    for end in range(last, 11, -1):
        if sum(money_in[end - 11 : end + 1]) < sum(money_out[end - 11 : end + 1]):
            break
        found = end
    return found


def plan(data: Data, price: int) -> Plan:
    a = data.assumptions
    rows, all_runs = [], {}
    for kind in a["kinds"]:
        notes = [i for i in data.interviews if i["kind"] == kind]
        all_runs[kind] = {case: run(data, kind, price, case) for case in CASES}
        rows.append(
            Row(
                kind=kind,
                interviews=len(notes),
                said_yes=sum(i["said_yes"] for i in notes),
                real=len(buyers(data, kind, price)),
                usual=all_runs[kind][USUAL],
                lasts=sum(r.lasts for r in all_runs[kind].values()),
            )
        )

    enough = [r for r in rows if r.real >= a["min_buyers"]]
    passing = sorted((r for r in enough if r.lasts >= a["min_cases"]), key=lambda r: -r.usual.sales)
    if passing:
        best = passing[0]
        if len(passing) > 1 and passing[1].usual.sales >= best.usual.sales * (1 - a["close_share"]):
            rivals = [best.kind, passing[1].kind]
            return Plan(price, rows, "close", None, rivals, None, _question(a, all_runs, rivals))
        return Plan(price, rows, "sell", best.kind, [], None, "")

    gaps = []
    for row in enough:
        ordered = sorted(all_runs[row.kind].values(), key=lambda r: r.cash_needed)
        needed = ordered[a["min_cases"] - 1]
        month = min(r.runs_out for r in ordered[: a["min_cases"]] if r.runs_out)
        gaps.append(Gap(row.kind, needed.cash_needed - a["cash"], month))
    return Plan(price, rows, "none", None, [], min(gaps, key=lambda g: g.dollars, default=None), "")


def _question(a: dict, all_runs: dict, rivals: list) -> str:
    """The interview question about the timing that moves the two rivals' sales the most."""

    def swing(kind: str, stage: int) -> int:
        ends = []
        for time in ("early", "late"):
            case = list(USUAL)
            case[stage] = time
            ends.append(all_runs[kind][tuple(case)].sales)
        return abs(ends[0] - ends[1])

    stage, kind = max(((s, k) for s in range(3) for k in rivals), key=lambda pair: swing(pair[1], pair[0]))
    ask = (
        "In which month can your signer sign the trial, at the latest?",
        "How many months does a trial take you, from signature to a result?",
        "How soon after a good trial can you sign the yearly license?",
    )[stage]
    return f"Ask {a['kinds'][kind]['long']}: {ask}"
