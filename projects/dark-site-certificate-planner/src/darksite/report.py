"""Puts the three futures side by side: nothing is done, the usual list, and the plan with the reader's own changes."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, timedelta

from .network import InputError, Network
from .trust import nice, path
from .work import Order, Result, Settings, Step, by_end_date, plan, simulate

MAX_LATEST = 40


def words(step: Step) -> str:
    return {
        "ca": f"Set up a new CA for the {step.target} tunnel",
        "trust": f"Add {step.ca} and its CRL to what {step.target} trusts",
        "cert": f"Give {step.target} a certificate signed by {step.ca}",
        "crl": f"Load new CRLs on {step.target}",
    }[step.kind]


def edited(orders: list[Order], edits: dict[str, dict], net: Network) -> list[Order]:
    known = {o.id for o in orders}
    if any(i not in known for i in edits):
        raise InputError(
            "The plan has other work orders now. Your changes to the old ones were not used. Press Back to the plan."
        )
    out = []
    for o in orders:
        e = edits.get(o.id, {})
        if e.get("skip"):
            continue
        day = e.get("day") or o.day
        if day < net.today:
            raise InputError(f"{o.id} cannot be done on {nice(day)}. Today is {nice(net.today)}.")
        out.append(replace(o, day=day))
    return sorted(out, key=lambda o: o.day)


def latest(net: Network, orders: list[Order], order: Order, settings: Settings, now: Result) -> date | None:
    """The last day for this order, with all the others where they are, that makes nothing worse."""
    low, high = order.day, net.today + timedelta(days=settings.days - 1)
    if order.id in now.blocked:
        return None

    def as_good(day: date) -> bool:
        moved = sorted((replace(o, day=day) if o.id == order.id else o for o in orders), key=lambda o: o.day)
        got = simulate(net, moved, settings)
        return got.days_dark() <= now.days_dark() and len(got.blocked) <= len(now.blocked)

    while low < high:
        middle = low + timedelta(days=((high - low).days + 1) // 2)
        if as_good(middle):
            low = middle
        else:
            high = middle - timedelta(days=1)
    return low


def gateways(net: Network) -> list[dict]:
    """What the certificate says, and what really holds for this gateway."""
    rows = []
    for g in net.gateways.values():
        ends = [(g.leaf.end, "its own certificate")]
        peer = net.at(net.hub, g.tunnel) if g.site != net.hub else net.at(net.far[0], g.tunnel)
        chain = path(peer, g) or [g.leaf]
        ends += [(c.end, f"the certificate of {c.label}") for c in chain[1:]]
        if g.strict and g.by_hand:
            ends += [
                (g.crls[c.key].end, f"the CRL of {c.label}, loaded by hand") for c in (path(g, peer) or [])[1:] if c.key in g.crls
            ]
        end, why = min(ends, key=lambda e: e[0])
        rows.append(
            {
                "name": g.name,
                "site": g.site,
                "tunnel": g.tunnel,
                "says": g.leaf.end,
                "holds": end,
                "why": why,
                "label": g.leaf.label,
                "crl_by": "hand" if g.by_hand else "itself",
                "crl_check": "strict" if g.strict else "off",
            }
        )
    return rows


def findings(net: Network) -> list[dict]:
    """What is wrong whatever the date is."""
    out = []
    outer, inner = (
        {c.key: c.label for g in net.gateways.values() if g.tunnel == t for c in g.trusts} for t in ("outer", "inner")
    )
    for ca in {c.key: c for g in net.gateways.values() for c in g.trusts}.values():
        if ca.weak:
            out.append(
                {
                    "gateway": ca.label,
                    "text": f"This CA is too weak: {ca.weak}.",
                    "do": "Plan a new CA that meets the rule. The work orders do not do that.",
                }
            )
    for g in net.gateways.values():
        for ca in g.trusts:
            if ca.key in outer and ca.key in inner:
                mine = {c.signer for p in net.gateways.values() if p.tunnel == g.tunnel for c in (p.leaf, *p.chain)}
                if ca.key not in mine:
                    out.append(
                        {
                            "gateway": g.name,
                            "text": f"It trusts {ca.label}, the CA of the other tunnel. Whoever steals the key of that CA can open both tunnels.",
                            "do": f"Take {ca.label} out of what {g.name} trusts.",
                        }
                    )
        if g.leaf.weak:
            out.append(
                {
                    "gateway": g.name,
                    "text": f"The certificate is too weak: {g.leaf.weak}.",
                    "do": "Ask for a certificate with a new key and do not wait for its end date.",
                }
            )
        if g.leaf.label != g.name:
            out.append(
                {
                    "gateway": g.name,
                    "text": f"The certificate is made out to {g.leaf.label}.",
                    "do": "Check that it is the right file.",
                }
            )
        chain = path(net.at(net.hub if g.site != net.hub else net.far[0], g.tunnel), g)
        if chain and (ca := min(chain[1:], key=lambda c: c.end)).end < g.leaf.end:
            out.append(
                {
                    "gateway": g.name,
                    "text": f"The certificate says {nice(g.leaf.end)}, but {ca.label} ends on {nice(ca.end)}. After that nobody accepts it.",
                    "do": "Renewing it alone does not help. The CA comes first.",
                }
            )
    signers = [{c.signer for g in net.gateways.values() if g.tunnel == t for c in (g.leaf, *g.chain)} for t in ("outer", "inner")]
    if signers[0] & signers[1] - {None}:
        out.append(
            {
                "gateway": "Both tunnels",
                "text": "One CA signs certificates of the outer and of the inner tunnel. Then the two tunnels are not independent.",
                "do": "Give each tunnel a CA of its own.",
            }
        )
    return out


def trips(net: Network, settings: Settings) -> list[dict]:
    """What the plan would cost in trips if the CRLs lived longer or came by themselves."""
    by_hand = [g for g in net.gateways.values() if g.by_hand and g.strict and net.sites[g.site].access == "visit"]
    if not by_hand:
        return []
    places = " and ".join(sorted({g.site for g in by_hand}))

    def count(n: Network, s: Settings) -> int:
        return sum(net.sites[o.site].access == "visit" for o in plan(n, s))

    out = [
        {
            "what": f"CRLs that live {settings.crl_days} days, as now",
            "trips": count(net, settings),
            "stolen": settings.crl_days,
            "use": None,
        }
    ]
    for days in (60, 90):
        if days != settings.crl_days:
            out.append(
                {
                    "what": f"CRLs that live {days} days",
                    "trips": count(net, settings.model_copy(update={"crl_days": days})),
                    "stolen": days,
                    "use": {"crl_days": days},
                }
            )
    own = replace(net, gateways={k: replace(g, by_hand=False) if g in by_hand else g for k, g in net.gateways.items()})
    out.append(
        {
            "what": f"{places} loads its CRLs itself",
            "trips": count(own, settings),
            "stolen": None,
            "use": {"itself": [g.name for g in by_hand]},
        }
    )
    return out


def lane(got: Result, orders: list[Order]) -> dict:
    return {
        "dark": got.dark,
        "days_dark": got.days_dark(),
        "work": [{"site": o.site, "day": o.day, "blocked": o.id in got.blocked} for o in orders],
        "blocked": [
            {
                "id": i,
                "site": next(o.site for o in orders if o.id == i),
                "day": next(o.day for o in orders if o.id == i),
                "why": w,
            }
            for i, w in got.blocked.items()
        ],
    }


def report(net: Network, settings: Settings, edits: dict[str, dict]) -> dict:
    nothing = simulate(net, [], settings)
    usual = by_end_date(net, settings)
    planned = plan(net, settings)
    mine = edited(planned, edits, net)
    result = simulate(net, mine, settings)
    small = len(mine) <= MAX_LATEST
    # After a change that does harm, "safe" is still measured against the plan as it was made.
    best = simulate(net, planned, settings)
    harmed = result.days_dark() > best.days_dark() or len(result.blocked) > len(best.blocked)
    base, base_result = (planned, best) if harmed else (mine, result)
    orders = []
    for o in planned:
        kept = next((m for m in mine if m.id == o.id), None)
        site = net.sites[o.site]
        day = kept.day if kept else o.day
        orders.append(
            {
                "id": o.id,
                "day": day,
                "planned": o.day,
                "site": o.site,
                "access": site.access,
                "ask_by": day - timedelta(days=site.lead_days) if site.access == "visit" else None,
                "steps": [words(s) for s in o.steps],
                "skipped": kept is None,
                "latest": latest(net, base, next(b for b in base if b.id == o.id), settings, base_result)
                if kept and small
                else None,
                "blocked": result.blocked.get(o.id),
            }
        )
    first = min(((spans[0]["from"], s) for s, spans in nothing.dark.items() if spans), default=None)
    return {
        "today": net.today,
        "last": net.today + timedelta(days=settings.days),
        "sites": [{"name": s, "access": net.sites[s].access} for s in net.far],
        "first": first
        and {
            "site": first[1],
            "day": first[0],
            "why": nothing.dark[first[1]][0]["why"],
            "says": min(net.at(first[1], t).leaf.end for t in ("outer", "inner")),
            "list_day": min(g.leaf.end for g in net.gateways.values()),
        },
        "lanes": {"nothing": lane(nothing, []), "list": lane(simulate(net, usual, settings), usual), "plan": lane(result, mine)},
        "orders": orders,
        "gateways": gateways(net),
        "findings": findings(net),
        "trips": trips(net, settings),
    }
