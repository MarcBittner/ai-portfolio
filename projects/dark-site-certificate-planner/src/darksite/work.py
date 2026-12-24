"""The work orders, what happens when they are carried out, and the plan that keeps every site up."""

from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from typing import Annotated, Literal

from pydantic import Field, model_validator

from .network import Cert, Crl, Gateway, Network, Strict
from .trust import dark, nice


class Settings(Strict):
    days: Annotated[int, Field(ge=30, le=365)] = 180
    crl_days: Annotated[int, Field(ge=7, le=365)] = 30
    certificate_days: Annotated[int, Field(ge=30, le=1095)] = 365
    spare_days: Annotated[int, Field(ge=1, le=30)] = 7
    ca_setup_days: Annotated[int, Field(ge=0, le=90)] = 7

    @model_validator(mode="after")
    def room(self):
        if self.spare_days * 2 > min(self.crl_days, self.certificate_days):
            raise ValueError("the days to spare must be at most half the life of a CRL and of a certificate")
        return self


@dataclass(frozen=True)
class Step:
    kind: Literal["ca", "trust", "cert", "crl"]
    target: str
    """The tunnel for a new CA, else the gateway."""
    ca: str = ""
    """The label of the CA to trust or to sign with."""


@dataclass(frozen=True)
class Order:
    id: str
    day: date
    site: str
    steps: tuple[Step, ...]


@dataclass
class Result:
    dark: dict[str, list[dict]] = field(default_factory=dict)
    blocked: dict[str, str] = field(default_factory=dict)

    def days_dark(self) -> int:
        return sum(d["days"] for spans in self.dark.values() for d in spans)

    def first(self) -> date | None:
        return min((s["from"] for spans in self.dark.values() for s in spans), default=None)


CA_YEARS = 5
LIST_DAYS = 14
"""How long before its end date the usual list renews a certificate."""


def anchor(net: Network, tunnel: str) -> Cert:
    """The CA that the sites of this tunnel accept the hub with. Of several, the one that ends first."""
    hub = net.at(net.hub, tunnel)
    signers = {c.signer for c in (hub.leaf, *hub.chain)}
    found = [c for g in net.gateways.values() if g.tunnel == tunnel for c in g.trusts if c.key in signers]
    return min(found, key=lambda c: c.end, default=hub.trusts[0])


def successor(net: Network, label: str) -> str:
    """The name of the next CA: the number at the end goes up until no CA of the network has it."""
    m = re.fullmatch(r"(.*?)(\d+)", label)
    base, number = (m[1], int(m[2]) + 1) if m else (f"{label} ", 2)
    taken = {c.label for g in net.gateways.values() for c in g.trusts}
    while f"{base}{number}" in taken:
        number += 1
    return f"{base}{number}"


def simulate(net: Network, orders: list[Order], settings: Settings) -> Result:
    """
    Plays the days one after the other. A day begins with what has run out by then, then comes its work, in the order
    of the list. A site that is dark at any moment of a day is dark on that day.
    """
    last = net.today + timedelta(days=settings.days)
    now: dict[str, Gateway] = dict(net.gateways)
    cas: dict[str, Cert] = {c.label: c for g in now.values() for c in g.trusts}
    out = Result({s: [] for s in net.far})
    waiting = sorted((o for o in orders if o.day <= last), key=lambda o: o.day)
    # Between two of these days nothing can change, so only they are looked at.
    days = {net.today, *(o.day for o in waiting)}
    days |= {d for g in now.values() for d in _turning_days(g)}

    while days:
        day = min(days)
        days.discard(day)
        if not net.today <= day < last:
            continue
        down = {s: dark(net, now, s, day) for s in net.far}
        seen = dict(down)
        for order in [o for o in waiting if o.day == day]:
            why = _hindrance(net, order, down, cas)
            if why:
                out.blocked[order.id] = why
                continue
            for step in order.steps:
                _do(step, day, now, cas, net, settings)
            for g in now.values():
                days |= {d for d in _turning_days(g) if d > day}
            down = {s: dark(net, now, s, day) for s in net.far}
            seen = {s: seen[s] or down[s] for s in net.far}
        for site, why in seen.items():
            if why and not down[site]:
                days.add(day + timedelta(days=1))  # repaired today, bright from tomorrow
            spans = out.dark[site]
            is_open = bool(spans) and spans[-1]["until"] is None
            if why and not is_open:
                spans.append({"from": day, "until": None, "why": why, "days": (last - day).days})
            elif not why and is_open:
                spans[-1]["until"] = day
                spans[-1]["days"] = (day - spans[-1]["from"]).days
    return out


def _turning_days(g: Gateway) -> set[date]:
    certs = (g.leaf, *g.chain, *g.trusts)
    return (
        {c.start for c in certs} | {c.end for c in certs} | {c.end for c in g.crls.values()} | {c.start for c in g.crls.values()}
    )


def _hindrance(net: Network, order: Order, down: dict[str, str | None], cas: dict[str, Cert]) -> str | None:
    site = net.sites[order.site]
    if site.access == "visit" and (order.day - net.today).days < site.lead_days:
        return f"A trip to {site.name} needs {site.lead_days} days. The first possible day is {nice(net.today + timedelta(days=site.lead_days))}."
    if site.access == "tunnel" and down.get(site.name):
        return f"{site.name} is dark, and the tunnel is the only way in. Somebody has to travel there."
    made = {successor(net, anchor(net, s.target).label) for s in order.steps if s.kind == "ca"}
    if missing := next((s.ca for s in order.steps if s.ca and s.ca not in cas and s.ca not in made), None):
        return f"{missing} does not exist yet."
    return None


def _do(step: Step, day: date, now: dict[str, Gateway], cas: dict[str, Cert], net: Network, settings: Settings) -> None:
    def crl(ca: Cert, before: Crl | None = None) -> Crl:
        return Crl(ca.key, day, day + timedelta(days=settings.crl_days), before.revoked if before else frozenset())

    if step.kind == "ca":
        old = anchor(net, step.target)
        label = successor(net, old.label)
        cas[label] = Cert(label, f"new {label}", f"new {label}", day, day + timedelta(days=365 * CA_YEARS), is_ca=True)
        return
    g = now[step.target]
    if step.kind == "trust":
        ca = cas[step.ca]
        now[g.name] = replace(g, trusts=(*g.trusts, ca), crls=g.crls | {ca.key: crl(ca)})
    elif step.kind == "cert":
        ca = cas[step.ca]
        end = min(day + timedelta(days=settings.certificate_days), ca.end)
        now[g.name] = replace(g, leaf=Cert(g.name, f"{g.name} {day}", ca.key, day, end, serial=-day.toordinal()), chain=())
    else:
        now[g.name] = replace(g, crls={c.key: crl(c, g.crls.get(c.key)) for c in g.trusts})


def by_end_date(net: Network, settings: Settings) -> list[Order]:
    """The usual list: sort everything by its printed end date and renew it 14 days before, the hub first. CRLs are not on it."""
    last = net.today + timedelta(days=settings.days)
    orders = []

    def when(end: date, site: str) -> date:
        return max(end - timedelta(days=LIST_DAYS), net.today + timedelta(days=net.sites[site].lead_days))

    for tunnel in ("outer", "inner"):
        ca = anchor(net, tunnel)
        new = successor(net, ca.label)
        for g in (g for g in net.gateways.values() if g.tunnel == tunnel and g.leaf.end < last):
            orders.append(Order(f"list {g.name}", when(g.leaf.end, g.site), g.site, (Step("cert", g.name, ca.label),)))
        if ca.end < last:
            for n, site in enumerate([net.hub, *net.far]):
                g = net.at(site, tunnel)
                first = (Step("ca", tunnel),) if site == net.hub else ()
                orders.append(
                    Order(
                        f"list {ca.label} {site}",
                        when(ca.end, site) + timedelta(days=n),
                        site,
                        (*first, Step("trust", g.name, new), Step("cert", g.name, new)),
                    )
                )
    return sorted(orders, key=lambda o: o.day)


def plan(net: Network, settings: Settings) -> list[Order]:
    """
    New CA: the hub trusts it first, then each site gets the trust and its certificate in one go, the hub's own
    certificate comes last. Everything else is done on the last safe day, or on a trip that is made anyway.
    """
    last = net.today + timedelta(days=settings.days)
    old = {t: anchor(net, t) for t in ("outer", "inner")}
    ending = [t for t in old if old[t].end < last]
    ready = net.today + timedelta(days=settings.ca_setup_days)
    found: list[tuple[date, str, list[Step]]] = []
    if ending:
        made = [s for t in ending for s in (Step("ca", t), Step("trust", net.at(net.hub, t).name, successor(net, old[t].label)))]
        found.append((ready, net.hub, made))

    # A trip waits for the last safe day. Where no trip is needed the change to the new CA is made at once.
    turned = dict.fromkeys(ending, ready)
    for n, site in enumerate(net.far, 1):
        turn = {
            t: old[t].end - timedelta(days=settings.spare_days + 1)
            if net.sites[site].access == "visit"
            else ready + timedelta(days=n)
            for t in ending
        }
        for day, steps, now_turned in _site_work(net, site, settings, old, turn, ready, last):
            found.append((day, site, steps))
            turned |= {t: max(turned[t], day) for t in now_turned}
    for day, steps, _ in _site_work(
        net, net.hub, settings, old, {t: d + timedelta(days=1) for t, d in turned.items()}, ready, last
    ):
        found.append((day, net.hub, steps))

    count: dict[str, int] = {}
    orders = []
    for day, name, steps in sorted(found, key=lambda f: f[0]):
        count[name] = count.get(name, 0) + 1
        orders.append(Order(f"{name}-{count[name]}", day, name, tuple(steps)))
    return orders


def _site_work(net: Network, name: str, settings: Settings, old: dict[str, Cert], turn: dict[str, date], ready: date, last: date):
    """The days on which somebody works at this site: (day, steps, tunnels that change to the new CA)."""
    spare, crl_life, leaf_life = (timedelta(days=d) for d in (settings.spare_days, settings.crl_days, settings.certificate_days))
    hub = name == net.hub
    mine = [net.at(name, t) for t in ("outer", "inner")]
    by_hand = [g for g in mine if g.strict and g.by_hand]
    leaf = {g.tunnel: g.leaf.end for g in mine}
    crl = {
        g.tunnel: min((g.crls[c.key].end if c.key in g.crls else net.today for c in _used(net, g)), default=date.max)
        for g in by_hand
    }
    if hub:
        crl = {t: min(d, ready + crl_life) if t in turn else d for t, d in crl.items()}
    signer = {t: old[t].label for t in old}
    earliest = net.today + timedelta(days=net.sites[name].lead_days)
    while True:
        needs = [d - spare for d in crl.values() if d < last]
        needs += [d - spare for t, d in leaf.items() if d < last and not (t in turn and turn[t] <= d - spare)]
        needs += turn.values()
        if not needs or (day := max(min(needs), earliest)) >= last:
            return
        steps, now_turned = [], []
        # Whoever is there anyway also does what would fall due before the next time.
        next_time = day + (crl_life if by_hand else timedelta(days=1))
        for g in by_hand:
            steps.append(Step("crl", g.name))
            crl[g.tunnel] = day + crl_life
        for g in mine:
            t = g.tunnel
            # The hub has to wait until all the others trust the new CA. A site may go first.
            if t in turn and day > ready and (day >= turn[t] or not hub):
                signer[t] = successor(net, old[t].label)
                steps += (
                    [Step("cert", g.name, signer[t])]
                    if hub
                    else [Step("trust", g.name, signer[t]), Step("cert", g.name, signer[t])]
                )
                del turn[t]
                now_turned.append(t)
                leaf[t] = day + leaf_life
            elif leaf[t] < last and leaf[t] - spare < next_time and not (t in turn and turn[t] <= leaf[t] - spare):
                steps.append(Step("cert", g.name, signer[t]))
                leaf[t] = day + leaf_life
        yield day, steps, now_turned
        earliest = day + timedelta(days=1)


def _used(net: Network, g: Gateway) -> list[Cert]:
    """The CAs whose CRL this gateway needs for the peers it talks to."""
    peers = [p for p in net.gateways.values() if p.tunnel == g.tunnel and p.site != g.site and net.hub in (p.site, g.site)]
    signers = {c.signer for p in peers for c in (p.leaf, *p.chain)}
    return [c for c in g.trusts if c.key in signers]
