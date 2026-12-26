"""Puts the parts together: replies become evidence, evidence becomes a plan, fixed rules say who may act on it."""

import functools

import numpy as np

from .learn import Lane, Learner, fit_lane, parse_log, price_steps, yes_chance
from .plan import Plan, plan
from .reader import far_from
from .sample import CALL_LIST, listed
from .shapes import Advice, Desk, Effect, Ladder, Reply, State

MIN_AUTHORITY_DAYS = 90
MIN_CARGO_COVER = 100_000
TRUST_FLOOR = 0.5
LADDER_START = 0.95


@functools.lru_cache(maxsize=64)
def lane_of(log: str) -> Lane:
    return fit_lane(parse_log(log))


def clock(minute: int) -> str:
    return f"{minute // 60}:{minute % 60:02d}"


def usd(x: float) -> str:
    return f"${round(x):,}"


def pct(x: float) -> str:
    return "under 1%" if 0 < x < 0.01 else "over 99%" if 0.99 < x < 1 else f"{round(x * 100)}%"


def buy_limit(load) -> int:
    return round(load.customer_pays * (100 - load.margin_pct) / 100)


def carrier_block(r: Reply) -> str | None:
    if r.carrier.authority_days < MIN_AUTHORITY_DAYS:
        return f"Operating authority is {r.carrier.authority_days} days old, the desk's rule is {MIN_AUTHORITY_DAYS}"
    if r.carrier.cargo_cover < MIN_CARGO_COVER:
        return f"Cargo insurance is {usd(r.carrier.cargo_cover)}, the desk's rule is {usd(MIN_CARGO_COVER)}"
    return None


def hold_of(r: Reply, lane: Lane) -> str | None:
    got = r.settled or r.reading
    if not r.settled and got.hold:
        return got.hold
    if got.kind == "unclear":
        return "This is not a clear answer to the offer."
    if not r.settled and got.kind == "ask" and far_from(got.amount, lane.rate):
        return f"{usd(got.amount)} is far from any rate on this lane."
    return None


def weigh(r: Reply, lane: Lane, state: State, m: Learner, every_no_is_price: bool = False) -> tuple[Learner, Effect]:
    """One reply's evidence. A blocked carrier, a held reading and a late truck say nothing about today's rate."""
    got = r.settled or r.reading
    kind, amount = got.kind, got.amount
    price = r.offer if kind == "yes" else amount if kind == "ask" else None
    late = got.ready is not None and got.ready > state.load.pickup
    blocked, held = carrier_block(r), hold_of(r, lane)
    if blocked:
        effect = "Not used. This carrier may not haul the load, so its price says nothing"
        price = None
    elif held:
        effect, price = "Not used until a person settles it", None
    elif kind == "ignore":
        effect = "Set aside by you"
    elif kind == "no_truck" or late:
        why = f"Truck is ready at {clock(got.ready)}, after pickup at {clock(state.load.pickup)}" if late else "Not about the rate"
        effect = f"{why}. Counts only as a carrier without a truck for this load"
        m, price = m.no(r.offer) if every_no_is_price else m.no_truck(), None
    elif kind == "yes":
        m, effect = m.yes(r.offer), f"Would move it for {usd(r.offer)} or less"
    elif kind == "ask":
        m = m.ask(amount, r.offer)
        effect = f"Would move it for {usd(amount)} or a little less" + (f", not for {usd(r.offer)}" if amount > r.offer else "")
    else:
        m, effect = m.no(r.offer), f"Would not move it for {usd(r.offer)}"
    return m, Effect(kind=kind, amount=amount, effect=effect, blocked=blocked, held=None if blocked else held,
                     price=price, rate_after=round(m.rate()), ordinary_after=m.ordinary())


def look_ahead(m: Learner, miss: int, calls: int) -> Plan:
    prices = price_steps(m.lane, miss)
    return plan(m.belief()[None], yes_chance(m.lane, prices), prices, miss, calls, np.array([m.avail()]))


def approvals(price: int, m: Learner, state: State) -> list[str]:
    out = []
    if m.ordinary() < TRUST_FLOOR:
        out.append(f"The chance that today is an ordinary day on this lane is {pct(m.ordinary())}. Below "
                   f"{pct(TRUST_FLOOR)} the tool may not send on its own")
    limit = buy_limit(state.load)
    if price > limit:
        out.append(f"{usd(price)} is above the buy limit of {usd(limit)}, which keeps {state.load.margin_pct}% margin")
    return out


def ladder_on_list(state: State, lane: Lane, step: int = 50) -> Ladder | None:
    """The same call list worked by the usual habit: start low, add a step after each no, take a close ask."""
    if not state.replies or not all(r.sample for r in state.replies):
        return None
    load = state.load
    calls = min((load.cover_by - load.start) // load.minutes_per_call, len(CALL_LIST))
    offer = round(lane.rate * LADDER_START / 25) * 25
    for i, c in enumerate(CALL_LIST[:calls], 1):
        if c.authority_days >= MIN_AUTHORITY_DAYS and c.lowest:
            if offer >= c.lowest:
                return Ladder(booked=offer, who=c.name, calls=i)
            if c.ask <= offer + step or (i == calls and c.ask < load.miss_cost):
                return Ladder(booked=c.ask, who=c.name, calls=i)
        offer += step
    return Ladder(booked=None, who=None, calls=calls)


def evaluate(state: State) -> Desk:
    load, lane = state.load, lane_of(state.log)
    start = m = Learner(lane)
    lane_only, every_no = Learner(lane, broken_share=0.0), Learner(lane)
    effects = []
    for r in state.replies:
        m, e = weigh(r, lane, state, m)
        lane_only, _ = weigh(r, lane, state, lane_only)
        every_no, _ = weigh(r, lane, state, every_no, every_no_is_price=True)
        effects.append(e)
    now = load.start + load.minutes_per_call * len(state.replies)
    calls = max(0, (load.cover_by - now) // load.minutes_per_call)
    ahead = look_ahead(m, load.miss_cost, calls)
    cost = float(ahead.cost[0])
    offers = [int(x) for x in ahead.offers[0]]
    if effects and effects[-1].price is not None:
        effects[-1].takeable = True

    def first(learner):
        return int(look_ahead(learner, load.miss_cost, calls).offers[0, 0]) if calls else None

    last = effects[-1] if effects else None
    held = [i for i, e in enumerate(effects) if e.held]
    who = state.replies[-1].carrier.name if effects else None
    if last and last.takeable and (last.kind == "yes" or last.price <= state.replies[-1].offer):
        advice = Advice(kind="book", offer=last.price, who=who, headline=f"Book {who} at {usd(last.price)}",
                        why=[f"{who} took the offer and passes the carrier check"])
    elif held:
        i = held[-1]
        advice = Advice(kind="settle", who=state.replies[i].carrier.name,
                        headline=f"Settle what {state.replies[i].carrier.name} meant", why=[effects[i].held])
    elif last and last.takeable and last.price <= min(cost, load.miss_cost):
        advice = Advice(kind="take", offer=last.price, who=who, headline=f"Take {who}'s {usd(last.price)}",
                        approval=approvals(last.price, m, state),
                        why=[f"Calling on is expected to cost {usd(cost)}, the chance of missing pickup included"])
    elif not calls:
        advice = Advice(kind="missed", headline="No time left to cover this load",
                        why=[f"It is {clock(now)} and cover-by is {clock(load.cover_by)}. Missing pickup costs {usd(load.miss_cost)}"])
    else:
        chance = float(m.takes(offers[:1])[0]) * m.avail()
        advice = Advice(kind="offer", offer=offers[0], headline=f"Offer the next carrier {usd(offers[0])}",
                        approval=approvals(offers[0], m, state), yes_chance=chance, why=[
                            f"{pct(chance)} chance that the next carrier takes it, with {calls} calls left before {clock(load.cover_by)}",
                            (f"Any more now costs more than it saves: carrying on from here is expected to cost {usd(cost)}, "
                            f"with {usd(load.miss_cost)} for a missed pickup counted in")])
    prices = np.linspace(lane.rate * 0.75, lane.rate * 1.5, 46)
    low, high = m.band()
    return Desk(
        now=now, calls_left=calls, lane_rate=round(lane.rate), lane_spread_pct=round(lane.spread * 100, 1),
        log_rows=lane.priced, rate=round(m.rate()), band=(round(low), round(high)), ordinary=m.ordinary(),
        truck_share=m.avail(), buy_limit=buy_limit(load), advice=advice, next_offers=offers,
        cover_chance=float(ahead.covered[0]), expected_cost=round(cost), lane_only_offer=first(lane_only),
        every_no_offer=first(every_no), chart_rates=[round(p) for p in prices],
        chart_history=[round(float(x), 4) for x in start.takes(prices)],
        chart_today=[round(float(x), 4) for x in m.takes(prices)], replies=effects,
        ladder=ladder_on_list(state, lane) if listed(state) else None)
