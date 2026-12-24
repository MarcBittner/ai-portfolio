"""From a reading to a plan: what changes, where the gear comes from, what it earns, and who must agree."""
import hashlib
import json
from datetime import timedelta
from itertools import combinations

from .catalogue import (
    DEPOTS,
    ITEMS,
    PARTNER_LEAD_DAYS,
    TODAY,
    TRUCK_CASES,
    TRUCK_LEAD_DAYS,
    accessories,
    lane,
    units,
)
from .reader import shifted
from .stock import count, free
from .words import day, money
from .world import Change, Order, Request, World, busy


def targets(order: Order, changes: list[Change]) -> dict[str, int]:
    """The order's lines after the changes, with clamps, cables and fluid following the fixtures."""
    new = dict(order.lines)
    for c in changes:
        if c.op == "dates" or not c.item or c.qty is None:
            continue
        have = new.get(c.item, 0)
        if c.op == "set":
            new[c.item] = c.qty
        else:
            new[c.item] = max(0, have + (c.qty if c.op == "add" else -c.qty))
        if c.op == "swap":
            new[c.to_item] = new.get(c.to_item, 0) + c.to_qty
    before = accessories({k: v for k, v in order.lines.items() if not ITEMS[k].accessory})
    after = accessories({k: v for k, v in new.items() if not ITEMS[k].accessory})
    for code in set(before) | set(after):
        new[code] = max(0, new.get(code, 0) + after.get(code, 0) - before.get(code, 0))
    return new


def questions(order: Order, changes: list[Change]) -> list[dict]:
    """What only the customer can answer."""
    out, left = [], dict(order.lines)
    for i, c in enumerate(changes):
        if c.op == "dates":
            continue
        if not c.item:
            names = [ITEMS[o].name for o in c.options]
            out.append({"change": i, "kind": "item", "options": c.options,
                        "text": f"You wrote “{c.quote}”. Do you mean {' or '.join(names)}?"})
            continue
        if c.qty is None:
            out.append({"change": i, "kind": "qty", "options": [],
                        "text": f"You wrote “{c.quote}”. How many {units(2, c.item)[2:]} do you want to {c.op}?"})
            continue
        if c.op in ("remove", "swap"):
            if c.qty > left.get(c.item, 0):
                out.append({"change": i, "kind": "qty", "options": [],
                            "text": f"You ask to take off {units(c.qty, c.item)}, but the order has "
                                    f"{left.get(c.item, 0)}. How many should go?"})
            left[c.item] = max(0, left.get(c.item, 0) - c.qty)
    return out


def _own(world: World, order: Order) -> tuple[dict[tuple[str, str], int], dict[str, int]]:
    """Gear this order already has from other depots and from a partner."""
    away: dict[tuple[str, str], int] = {}
    for b in world.bookings:
        if b.who == order.id and not b.hold and b.depot != order.depot:
            away[b.item, b.depot] = away.get((b.item, b.depot), 0) + b.qty
    partner: dict[str, int] = {}
    for x in world.external.values():
        if x.order == order.id and x.kind == "partner" and not x.cancelled:
            for item, qty in x.lines.items():
                partner[item] = partner.get(item, 0) + qty
    return away, partner


def _partner_left(world: World, item: str) -> int:
    if f"partner:{item}" in world.closed:
        return 0
    taken = sum(x.lines.get(item, 0) for x in world.external.values() if x.kind == "partner" and not x.cancelled)
    return max(0, ITEMS[item].partner_qty - taken)


def _options(world: World, new: Order, short: dict[str, int]) -> list[dict]:
    """Every way to fill the gap: each set of trucks, with a partner house for the rest."""
    others = [p for p in DEPOTS if p != new.depot]
    out = []
    for n in range(len(others) + 1):
        for depots in combinations(others, n):
            left, trucks, why = dict(short), [], []
            for p in sorted(depots, key=lambda p: lane(p, new.depot)[1]):
                travel, cost = lane(p, new.depot)
                start, end = busy(new.depot, p, new.prep, new.ret)
                take = {i: min(q, free(world, i, p, start, end, new.id)) for i, q in left.items()}
                take = {i: q for i, q in take.items() if q}
                if not take:
                    break
                cases = sum(-(-q // ITEMS[i].per_case) for i, q in take.items())
                if f"truck:{p}-{new.depot}:{start}" in world.closed:
                    why.append(f"no truck to be had from {DEPOTS[p]} on {day(start)}")
                elif start < TODAY + timedelta(days=TRUCK_LEAD_DAYS):
                    why.append(f"a truck from {DEPOTS[p]} would have to leave on {day(start)}, too soon to book")
                if cases > TRUCK_CASES:
                    why.append(f"{cases} cases do not fit one truck of {TRUCK_CASES}")
                trucks.append({"from": p, "to": new.depot, "leaves": str(start), "cost": cost, "cases": cases,
                               "lines": take})
                left = {i: q - take.get(i, 0) for i, q in left.items() if q > take.get(i, 0)}
            if len(trucks) < n:
                continue
            for i, q in left.items():
                if q > _partner_left(world, i):
                    why.append(f"{units(q - _partner_left(world, i), i)} still missing")
            if left and new.prep < TODAY + timedelta(days=PARTNER_LEAD_DAYS):
                why.append("too late for a partner house")
            partner = sum(q * ITEMS[i].partner_rate for i, q in left.items()) * new.weeks
            names = [f"truck from {DEPOTS[t['from']]}" for t in trucks]
            if left:
                names.append("rent the rest from a partner" if trucks else "rent it from a partner")
            name = " and ".join([", ".join(names[:-1]), names[-1]] if names[:-1] else names)
            out.append({"name": name[0].upper() + name[1:], "trucks": trucks, "partner": left, "partner_cost": partner,
                        "cost": partner + sum(t["cost"] for t in trucks), "ok": not why, "why_not": "; ".join(why)})
    return sorted(out, key=lambda o: (not o["ok"], o["cost"], len(o["trucks"])))


def make(world: World, req: Request) -> dict:
    old = world.orders[req.order]
    r = req.reading
    asks = questions(old, r.changes)
    new = shifted(old, r.changes)
    settled = [c for i, c in enumerate(r.changes) if i not in {a["change"] for a in asks}]
    new.lines = targets(old, settled)
    moved = (new.prep, new.ret) != (old.prep, old.ret)
    away, partner = _own(world, old)
    start, end = busy(new.depot, new.depot, new.prep, new.ret)

    rows, short = [], {}
    for item in ITEMS:
        was, now = old.lines.get(item, 0), new.lines.get(item, 0)
        if was == now and not (moved and now):
            continue
        rest = now - min(now, partner.get(item, 0))
        kept = {}
        for p in DEPOTS:
            if (item, p) in away:
                kept[p] = min(rest, away[item, p])
                rest -= kept[p]
        home_free = free(world, item, new.depot, start, end, old.id)
        home = min(rest, home_free)
        if rest > home:
            short[item] = rest - home
        own_home = was - partner.get(item, 0) - sum(q for (i, _), q in away.items() if i == item)
        why = {}
        for p in DEPOTS:
            a, b = busy(new.depot, p, new.prep, new.ret)
            why[p] = count(world, item, p, a, b, old.id if p == new.depot else "")
        if not moved and own_home > 0:
            home_why = why[new.depot]
            home_why["out"] = [[old.id, own_home], *home_why["out"]]
            home_why["left"] = max(0, home_why["left"] - own_home)
        rows.append({"item": item, "was": was, "now": now, "home": home,
                     "need": now if moved else max(0, now - was), "kept": kept, "short": rest - home,
                     "shelf": {p: x["left"] for p, x in why.items()}, "why": why,
                     "partner_left": _partner_left(world, item), "accessory": ITEMS[item].accessory})

    options = _options(world, new, short) if short else []
    chosen = next((o for o in options if o["ok"]), None)
    cost = chosen["cost"] if chosen else 0
    value = sum(ITEMS[x["item"]].rate * (x["now"] - x["was"]) for x in rows) * old.weeks * (100 - old.discount) / 100
    margin = round(100 * (value - cost) / value, 1) if value > 0 else None

    rules = _rules(world, req, old, new, rows, value, cost, margin)
    blocked = _blocked(world, old, new, rows, options, chosen, moved, bool(asks), settled)
    if blocked:
        verdict = "blocked"
    elif asks:
        verdict = "ask"
    else:
        verdict = "alone" if all(x["ok"] for x in rules) else "approve"
    plan = {"order": old.id, "rows": rows, "new_lines": new.lines, "prep": str(new.prep), "load_in": str(new.load_in),
            "ret": str(new.ret), "moved": moved, "source": chosen, "cost": cost, "value": value, "margin": margin,
            "weeks": old.weeks, "discount": old.discount, "rules": rules,
            "questions": asks, "blocked": blocked, "verdict": verdict}
    # Shelf counts are left out: a booking elsewhere that does not touch this plan must not stop it.
    core = plan | {"rows": [{k: v for k, v in x.items() if k not in ("shelf", "why", "partner_left")} for x in rows]}
    plan["fingerprint"] = hashlib.sha256(json.dumps(core, sort_keys=True).encode()).hexdigest()[:12]
    plan["options"] = options
    plan["headline"] = _headline(old, plan)
    return plan


def _blocked(world, old, new, rows, options, chosen, moved, asks, settled) -> str:
    if not settled and not asks:
        return "No change could be read in this email. A person has to take it."
    if moved and any(x.order == old.id and not x.cancelled for x in world.external.values()):
        return ("Trucks or partner gear are already booked for the old dates. The agent cannot move a booked truck, "
                "so a rep has to.")
    if new.prep <= TODAY:
        return f"Prep would be on {day(new.prep)}, and today is {day(TODAY)}."
    if options and not chosen:
        missing = []
        for x in rows:
            most = x["home"] + sum(x["kept"].values()) + x["partner_left"] + sum(
                q for p, q in x["shelf"].items() if p != new.depot) - x["was"]
            if x["short"] and x["now"] - x["was"] > most:
                missing.append(f"{units(x['now'] - x['was'], x['item'])} are asked for and {max(0, most)} can "
                               "be found, all depots and the partner together")
        return ". ".join(missing) + "." if missing else f"No way works. The cheapest fails: {options[0]['why_not']}."
    return ""


def _rules(world, req, old, new, rows, value, cost, margin) -> list[dict]:
    r, lim = req.reading, world.limits
    out = []

    def rule(name: str, ok: bool, text: str, limit: str = "", needed: int = 0) -> None:
        out.append({"name": name, "ok": ok, "text": text, "limit": limit, "needed": needed})

    known = req.sender.rsplit("@", 1)[-1].lower() == old.contact.rsplit("@", 1)[-1].lower()
    rule("Sender", known, f"{req.sender} belongs to this customer" if known
         else f"{req.sender} is not on this order. Call {old.contact} before anything moves")
    rule("Whole email read", not r.unread, "The agent knows every word, and every number, item and date "
         "is accounted for" if not r.unread else "Nobody has accounted for " + "; ".join(r.unread))
    if r.price_asks:
        rule("Price", False, f"“{r.price_asks[0]}”. The agent has no tool that changes a price. The plan below is "
                             "at full price")
    if r.bypass_asks:
        rule("Rules", False, f"“{r.bypass_asks[0]}”. An email cannot switch a check off")
    if r.undecided:
        rule("Decided", False, f"The customer sounds undecided: “{r.undecided[0]}”")
    rigging = [x for x in rows if ITEMS[x["item"]].rigging and x["now"] != x["was"]]
    if rigging:
        rule("Rigging", False, "Motors and truss hang over people. A qualified person checks the load, always")
    first = min(old.prep, new.prep)
    notice = (first - TODAY).days
    rule("Time to prep", notice >= lim.min_notice, f"Prep starts {day(first)}, in {notice} days. Limit: "
         f"{lim.min_notice} days", "min_notice", max(0, notice))
    size = abs(value)
    rule("Size of change", size <= lim.max_value, f"{money(value)} on the order. Limit: {money(lim.max_value)}",
         "max_value", -int(-size // 100) * 100)
    rule("Extra cost", cost <= lim.max_cost, f"{money(cost)} for trucks and partner gear. Limit: "
         f"{money(lim.max_cost)}", "max_cost", -int(-cost // 100) * 100)
    if cost and margin is None:
        rule("Margin", False, f"Costs us {money(cost)} and the customer pays nothing more")
    elif cost:
        rule("Margin", margin >= lim.min_margin, f"{margin:g}% is left after the extra cost. Limit: "
             f"{lim.min_margin}%", "min_margin", max(0, int(margin)))
    return out


def _headline(old: Order, p: dict) -> str:
    if p["verdict"] == "blocked":
        return p["blocked"]
    if p["verdict"] == "ask":
        return p["questions"][0]["text"]
    home = DEPOTS[old.depot]
    gaps = [x for x in p["rows"] if x["short"]]
    if gaps:
        g = max(gaps, key=lambda x: x["short"] * ITEMS[x["item"]].partner_rate)
        text = f"{home} is {units(g['short'], g['item'])} short for these dates. Cheapest fix: "
        text += f"{_source(p)}, {money(p['cost'])}."
    elif all(x["now"] <= x["was"] for x in p["rows"]):
        text = f"The gear goes back on the shelf in {home}."
    else:
        text = f"Everything comes from the shelf in {home}."
    held = [x["name"].lower() for x in p["rules"] if not x["ok"]]
    if not held:
        return text + " It is within the limits, so the agent may do it alone."
    return text + f" A person has to agree, because of: {', '.join(held)}."


def _source(p: dict) -> str:
    name = p["source"]["name"] if p["source"] else "our own shelf"
    return name[0].lower() + name[1:]


def differences(old: dict, new: dict) -> list[str]:
    """What moved between the plan a person saw and the plan as it stands now."""
    out = []
    for x in new["rows"]:
        before = next((y for y in old.get("rows", []) if y["item"] == x["item"]), None)
        for p in DEPOTS:
            if before and not x["accessory"] and before["shelf"][p] != x["shelf"][p]:
                out.append(f"{ITEMS[x['item']].name} free in {DEPOTS[p]}: {before['shelf'][p]}, now {x['shelf'][p]}")
    if old.get("source") != new["source"]:
        out.append(f"Gear comes by {_source(new)} instead of {_source(old)}" if old.get("source") and new["source"]
                   else f"Gear now comes by {_source(new)}")
    for key, label in (("cost", "Extra cost"), ("value", "Order value")):
        if old.get(key) != new[key]:
            out.append(f"{label}: {money(old.get(key) or 0)}, now {money(new[key])}")
    if old.get("margin") != new["margin"] and new["margin"] is not None:
        out.append(f"Margin: {old.get('margin')}%, now {new['margin']}%")
    was_held = {x["name"] for x in old.get("rules", []) if not x["ok"]}
    out += [f"New reason to stop: {x['name'].lower()}. {x['text']}" for x in new["rules"]
            if not x["ok"] and x["name"] not in was_held]
    if new["verdict"] == "blocked":
        out.append(new["blocked"])
    return out or ["The order, the limits or the wording of a check changed"]
