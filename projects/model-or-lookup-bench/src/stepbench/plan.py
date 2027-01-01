"""Who does a step: a clerk, a lookup or rule, a model, or the rule first and the model for what it leaves.

Each way is priced per order on a cautious count: not the mistakes seen, but the most there could be (95% sure)
given how few orders were tried. An answer either goes in alone or is confirmed by a clerk, whichever is cheaper.
"""
from dataclasses import dataclass
from functools import lru_cache
from math import ceil, exp, lgamma, log


@dataclass(frozen=True)
class Route:
    answered: int
    wrong: int

    def __post_init__(self):
        if not 0 <= self.wrong <= self.answered:
            raise ValueError("Wrong answers cannot be more than answers.")


@dataclass(frozen=True)
class Counts:
    n: int
    rule: Route
    rest: Route  # the model, only on orders the rule handed over
    model: Route  # the model on every order

    def __post_init__(self):
        if self.n < 1:
            raise ValueError("At least one order is needed.")
        if self.rule.answered + self.rest.answered > self.n or self.model.answered > self.n:
            raise ValueError("More answers than cases tried. The rule's answers and the model's answers on what the rule left "
                             "may not add up to more than the cases.")


@dataclass(frozen=True)
class Money:
    volume: float
    hourly: float
    slip: float  # share of wrong answers a clerk waves through while confirming
    model_price: float


@dataclass(frozen=True)
class StepMoney:
    minutes: float
    confirm: float  # seconds
    mistake: float
    rule_keep: float  # a month
    model_keep: float


@lru_cache(maxsize=20_000)
def upper_bound(wrong: int, n: int) -> float:
    """One-sided 95% Clopper-Pearson limit on the share of wrong answers."""
    if n == 0 or wrong >= n:
        return 1.0
    if wrong == 0:
        return 1 - 0.05 ** (1 / n)

    def at_most(p):
        return sum(exp(lgamma(n + 1) - lgamma(k + 1) - lgamma(n - k + 1) + k * log(p) + (n - k) * log(1 - p))
                   for k in range(wrong + 1))

    low, high = wrong / n, 1 - 1e-12
    for _ in range(50):
        mid = (low + high) / 2
        low, high = (mid, high) if at_most(mid) > 0.05 else (low, mid)
    return high


def _answer(route: Route, s: StepMoney, m: Money) -> tuple[str, float]:
    worst = upper_bound(route.wrong, route.answered)
    alone = worst * s.mistake
    confirmed = s.confirm / 3600 * m.hourly + worst * m.slip * s.mistake
    return ("alone", alone) if alone <= confirmed else ("confirm", confirmed)


def options(c: Counts, s: StepMoney, m: Money) -> list[dict]:
    """The four ways, cheapest first. At the same price the simpler one comes first."""
    by_hand = s.minutes / 60 * m.hourly
    none = Route(0, 0)
    out = []
    for shape, rule, model, read, keep in (
            ("hand", none, none, 0, 0), ("rule", c.rule, none, 0, s.rule_keep),
            ("rule+model", c.rule, c.rest, c.n - c.rule.answered, s.rule_keep + s.model_keep),
            ("model", none, c.model, c.n, s.model_keep)):
        cost, clerk, modes = read / c.n * m.model_price, 0.0, {"rule": None, "model": None}
        for who, route in (("rule", rule), ("model", model)):
            if route.answered:
                modes[who], each = _answer(route, s, m)
                cost += route.answered / c.n * each
                if modes[who] == "confirm":
                    clerk += route.answered / c.n * s.confirm / 60
        left = (c.n - rule.answered - model.answered) / c.n
        cost += left * by_hand
        out.append({"shape": shape, "rule_mode": modes["rule"], "model_mode": modes["model"], "hand_share": left,
                    "per_order": cost + keep / m.volume, "before_keep": cost, "keep": keep,
                    "month": cost * m.volume + keep, "clerk_minutes": clerk + left * s.minutes})
    return sorted(out, key=lambda o: round(o["per_order"], 9))


def clean_orders_needed(route: Route, s: StepMoney, m: Money, limit: int = 1_000_000) -> int | None:
    """Further answers without a mistake before this route may run alone. None when that is out of reach."""
    def alone(n):
        return _answer(Route(n, route.wrong), s, m)[0] == "alone"

    low, high = route.answered, max(route.answered, 1)
    if alone(low):
        return 0
    while not alone(high):
        low, high = high, high * 2
        if high > limit:
            return None
    while high - low > 1:
        mid = (low + high) // 2
        low, high = (low, mid) if alone(mid) else (mid, high)
    return high - route.answered


def volume_where_it_pays(without: float, with_it: float, keep: float) -> int | None:
    """Orders a month from which a saving per order covers a fixed monthly cost."""
    saving = without - with_it
    return ceil(round(keep / saving, 6)) if saving > 1e-9 else None
