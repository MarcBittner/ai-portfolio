"""Carry waterfall in integer cents. Every cent of a distribution lands in exactly one tier line."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date
from decimal import ROUND_FLOOR, ROUND_HALF_EVEN, Decimal, localcontext

WHOLE_FUND = "whole-fund"
DEAL_BY_DEAL = "deal-by-deal"


@dataclass(frozen=True)
class Terms:
    carry_pct: Decimal
    hurdle_pct: Decimal
    catchup_pct: Decimal
    structure: str


@dataclass(frozen=True)
class Flow:
    on: date
    kind: str  # "call" | "distribution"
    deal: str
    cents: int


def _cents(x: Decimal) -> int:
    return int(x.to_integral_value(rounding=ROUND_HALF_EVEN))


def _floor(x: Decimal) -> int:
    return int(x.to_integral_value(rounding=ROUND_FLOOR))


class _Account:
    """Capital, hurdle balance and profit split for one fund, or one deal."""

    def __init__(self) -> None:
        self.capital = 0
        self.hurdle = Decimal(0)
        self.profit = 0
        self.gp = 0
        self.last: date | None = None

    def accrue(self, on: date, rate: Decimal) -> None:
        if self.last and self.hurdle > 0:
            with localcontext() as ctx:
                ctx.prec = 34
                self.hurdle *= (1 + rate) ** (Decimal((on - self.last).days) / 365)
        self.last = on

    def distribute(self, amount: int, t: Terms) -> dict[str, int]:
        k, c = t.carry_pct / 100, t.catchup_pct / 100
        roc = min(amount, self.capital)
        self.capital -= roc
        self.hurdle -= roc
        left = amount - roc
        pref = min(left, max(_cents(self.hurdle) - self.capital, 0))
        self.hurdle -= pref
        left -= pref
        self.profit += pref
        catch_total = catch_gp = 0
        if c > k and left:
            need = (k * self.profit - self.gp) / (c - k)
            catch_total = min(left, max(_cents(need), 0))
            catch_gp = _floor(c * catch_total)
            left -= catch_total
            self.profit += catch_total
            self.gp += catch_gp
        split_gp = _floor(k * left)
        self.profit += left
        self.gp += split_gp
        return {
            "return_of_capital_lp": roc,
            "preferred_return_lp": pref,
            "catch_up_gp": catch_gp,
            "catch_up_lp": catch_total - catch_gp,
            "split_lp": left - split_gp,
            "split_gp": split_gp,
        }


def run(terms: Terms, flows: list[Flow]) -> dict:
    ordered = sorted(flows, key=lambda f: (f.on, f.kind != "call"))
    accounts: dict[str, _Account] = {}
    rows = []
    for f in ordered:
        key = f.deal if terms.structure == DEAL_BY_DEAL else "fund"
        a = accounts.setdefault(key, _Account())
        a.accrue(f.on, terms.hurdle_pct / 100)
        if f.cents < 0:
            raise ValueError("amounts must be positive")
        if f.kind == "call":
            a.capital += f.cents
            a.hurdle += f.cents
            continue
        tiers = a.distribute(f.cents, terms)
        gp = tiers["catch_up_gp"] + tiers["split_gp"]
        rows.append({"on": f.on.isoformat(), "deal": f.deal, "cents": f.cents, "tiers": tiers,
                     "gp": gp, "lp": f.cents - gp})
    return {
        "terms": {k: str(v) for k, v in asdict(terms).items()},
        "distributions": rows,
        "gp_total": sum(r["gp"] for r in rows),
        "lp_total": sum(r["lp"] for r in rows),
    }


def clawback(terms: Terms, flows: list[Flow]) -> int:
    """Carry paid deal by deal beyond what the same flows earn on a whole-fund basis."""
    deal = run(Terms(terms.carry_pct, terms.hurdle_pct, terms.catchup_pct, DEAL_BY_DEAL), flows)
    fund = run(Terms(terms.carry_pct, terms.hurdle_pct, terms.catchup_pct, WHOLE_FUND), flows)
    return max(deal["gp_total"] - fund["gp_total"], 0)


@dataclass(frozen=True)
class Member:
    name: str
    points: int
    start: date
    vest_months: int = 48
    cliff_months: int = 12

    def vested_fraction(self, on: date) -> Decimal:
        months = (on.year - self.start.year) * 12 + on.month - self.start.month
        if on.day < self.start.day:
            months -= 1
        if months < self.cliff_months:
            return Decimal(0)
        return min(Decimal(months) / self.vest_months, Decimal(1))


def split_exact(total: int, weights: list[int]) -> list[int]:
    """Largest-remainder split: the parts always add back to the total."""
    s = sum(weights)
    parts = [total * w // s for w in weights]
    order = sorted(range(len(weights)), key=lambda i: (-(total * weights[i] % s), i))
    for i in order[: total - sum(parts)]:
        parts[i] += 1
    return parts


def allocate(result: dict, members: list[Member]) -> dict:
    held = {m.name: {"awarded": 0, "vested": 0, "unvested": 0} for m in members}
    journal = []
    for n, row in enumerate(result["distributions"], 1):
        on = date.fromisoformat(row["on"])
        lines = [("Distributable cash", row["cents"]), ("Payable to investors", -row["lp"])]
        for m, share in zip(members, split_exact(row["gp"], [m.points for m in members]),
                            strict=True):
            vested = _floor(m.vested_fraction(on) * share)
            h = held[m.name]
            h["awarded"] += share
            h["vested"] += vested
            h["unvested"] += share - vested
            if vested:
                lines.append((f"Carry payable: {m.name}", -vested))
            if share - vested:
                lines.append((f"Unvested carry reserve: {m.name}", -(share - vested)))
        journal.append({"entry": n, "on": row["on"], "deal": row["deal"], "lines": lines,
                        "balance": sum(v for _, v in lines)})
    return {"members": held, "journal": journal}
