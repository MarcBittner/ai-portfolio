"""Turns the chosen plan into the screen: three plans side by side, a reason per product, what each limit is worth."""
import hashlib
from dataclasses import asdict
from math import inf

from .planner import MAY_SERVE, READY, SIGNOFF, UNCLEAR, UNTESTED, WEEK_HOURS, Desk, Option, Solution, usage
from .schema import Product, Review

STEPS = {"hours": (8, 24), "spend": (5000,)}


def usd(n: float) -> str:
    return f"${n:,.0f}"


def amount(name: str, n: float) -> str:
    n = round(n)
    return f"{n:,} review hours" if name == "hours" else f"{usd(n)} outside spend" if name == "spend" else f"{n:,} {name}"


def build(review: Review) -> dict:
    desk = Desk(review)
    best = desk.solve(tidy=True)
    return {
        "fingerprint": fingerprint(review),
        "review": review.model_dump(mode="json"),
        "plans": [asked(desk), smallest(desk), advised(desk, best)],
        "advice": [advise(desk, p, best) for p in review.products] if best else [],
        "problem": None if best else no_plan(desk),
        "released": desk.released,
        "worth": worth(desk, best) if best else [],
        "tests_next": tests_next(desk, best) if best else [],
        "setups": {p.id: [setup_row(desk, p, a) for a in desk.assessed[p.id]] for p in review.products},
    }


def fingerprint(review: Review) -> str:
    return hashlib.sha256(review.model_dump_json().encode()).hexdigest()[:12]


def setup_row(desk: Desk, p: Product, a) -> dict:
    row = asdict(a)
    row["gpu"], row["reference"] = p.setups[a.index].gpu, a.index == 0
    row["rent"] = rent(desk, p, a) if a.size and a.size.gpus else 0
    return row


def rent(desk: Desk, p: Product, a) -> int:
    return round(a.size.gpus * desk.gpus[p.setups[a.index].gpu].rent_usd_hour * WEEK_HOURS)


def _plan(desk: Desk, name: str, note: str, gpus: dict, hours: int, cost: int | None, rows: list, started: int) -> dict:
    cap = desk.capacity()
    faults = [r["id"] for r in rows if r["status"] != READY and name != "Advised"]
    launches = sum(p.stage == "launch" for p in desk.r.products)
    over = [f"{gpus[g] - cap[g]:,.0f} {g} short" for g in desk.gpus if gpus[g] > cap[g]]
    return {"name": name, "note": note, "gpus": [{"id": g, "used": gpus[g], "have": cap[g]} for g in desk.gpus],
            "hours": hours, "hours_have": cap["hours"], "cost": cost, "faults": faults, "rows": rows, "started": started,
            "launches": launches, "over": over, "ok": not over and not faults}


def _rows(desk: Desk, picks: dict[str, int], counts: dict[str, int]) -> list[dict]:
    rows = [(pid, desk.assessed[pid][i]) for pid, i in picks.items()]
    return [{"id": pid, "choice": a.label, "gpus": counts[pid], "gpu": _gpu(desk, pid, a.index), "status": a.status,
             "why": a.reason + "."} for pid, a in rows]


def _gpu(desk: Desk, pid: str, setup: int) -> str | None:
    return next(p for p in desk.r.products if p.id == pid).setups[setup].gpu


def asked(desk: Desk) -> dict:
    gpus = {g: sum(p.asked.count for p in desk.r.products if p.asked.gpu == g) for g in desk.gpus}
    return _plan(desk, "As the teams asked", "Every request granted, on today's setup", gpus, 0, None,
                 _rows(desk, {p.id: 0 for p in desk.r.products}, {p.id: p.asked.count for p in desk.r.products}),
                 sum(p.stage == "launch" for p in desk.r.products))


def smallest(desk: Desk) -> dict:
    picks, counts, gpus = {}, {}, dict.fromkeys(desk.gpus, 0)
    for p in desk.r.products:
        fits = [a for a in desk.assessed[p.id] if a.size and a.size.gpus]
        a = min(fits, key=lambda a: rent(desk, p, a), default=desk.assessed[p.id][0])
        picks[p.id], counts[p.id] = a.index, a.size.gpus if a.size else 0
        if a.size:
            gpus[p.setups[a.index].gpu] += a.size.gpus
    return _plan(desk, "Shrink everything", "Smallest setup that is fast enough, whatever the tests say", gpus, 0, None,
                 _rows(desk, picks, counts), sum(p.stage == "launch" for p in desk.r.products))


def advised(desk: Desk, best: Solution | None) -> dict:
    if best is None:
        return _plan(desk, "Advised", "No plan fits these limits", dict.fromkeys(desk.gpus, 0), 0, None, [], 0) | {
            "ok": False}
    gpus = {g: int(sum(usage(o, g) for o in best.options)) for g in desk.gpus}
    launches = {p.id for p in desk.r.products if p.stage == "launch"}
    started = sum(o.product in launches and o.place != "wait" for o in best.options)
    plan = _plan(desk, "Advised", "Only setups whose tests hold, reviewed in time", gpus,
                 sum(o.hours for o in best.options), best.cost, [], started)
    return plan | {"spend": sum(o.spend for o in best.options), "delay": sum(o.delay for o in best.options),
                   "spend_have": desk.r.limits.outside_spend}


def choice(desk: Desk, o: Option) -> str:
    if o.place == "wait":
        return "Wait"
    a = desk.assessed[o.product][o.setup]
    return a.label + {"reserved": "", "rented": ", rented", "outside": ""}[o.place]


def advise(desk: Desk, p: Product, best: Solution) -> dict:
    o = next(o for o in best.options if o.product == p.id)
    a = desk.assessed[p.id][o.setup] if o.setup is not None else None
    ref = desk.assessed[p.id][0]
    return {"id": p.id, "option": o.id, "setup": o.setup, "choice": choice(desk, o), "place": o.place, "held": p.id in desk.holds,
            "action": action(p, o), "need": ref.size.gpus if ref.size else 0, "gpus": a.size.gpus if a and a.size else 0,
            "gpu": p.setups[o.setup].gpu if a else None, "hours": o.hours, "cost": o.cost, "status": o.status,
            "why": why(desk, p, o, a, best), "blocked": blocked(desk, p, a)}


def action(p: Product, o: Option) -> str:
    if o.place == "wait":
        return "Wait"
    if p.stage == "launch":
        return "Start"
    if o.setup != 0:
        return "Change"
    return "Rent" if o.place == "rented" else "Keep"


def why(desk: Desk, p: Product, o: Option, a, best: Solution) -> str:
    if o.place == "wait":
        return why_wait(desk, p, best)
    out = []
    ref = desk.assessed[p.id][0]
    if o.setup and a.size and ref.size and ref.size.gpus and p.setups[0].gpu == p.setups[o.setup].gpu:
        out.append(f"Uses {a.size.gpus} {p.setups[0].gpu} in place of {ref.size.gpus}.")
    elif a.size and p.asked.gpu == p.setups[o.setup].gpu and p.asked.count != a.size.gpus:
        out.append(f"The peak needs {a.size.gpus} {p.asked.gpu}, not the {p.asked.count} asked for.")
    out.append(a.reason + ".")
    if o.place in ("rented", "outside"):
        what = "rented GPUs" if o.place == "rented" else "the outside model"
        own = [x for x in desk.options[p.id] if x.place == "reserved"]
        other = desk.solve(options={p.id: own}, holds=_without(desk, p)) if own else None
        out.append(f"Costs {usd(o.spend)} a week on {what}; " + (
            "no other plan is cheaper." if other and other.cost == best.cost
            else f"keeping it on your own GPUs would cost {usd(other.cost - best.cost)} more elsewhere." if other
            else "no plan fits with it on your own GPUs."))
    return " ".join(out)


def blocked(desk: Desk, p: Product, a) -> str:
    """The cheapest smaller setup that its tests keep out."""
    if a is None or a.size is None:
        return ""
    small = [b for b in desk.assessed[p.id] if b.size and b.size.gpus and b.status not in MAY_SERVE
             and rent(desk, p, b) < rent(desk, p, a)]
    b = min(small, key=lambda b: rent(desk, p, b), default=None)
    return f"{b.label} would use {b.size.gpus} {p.setups[b.index].gpu}. {b.reason}." if b else ""


def _without(desk: Desk, p: Product) -> dict[str, str]:
    return {k: v for k, v in desk.holds.items() if k != p.id}


def why_wait(desk: Desk, p: Product, best: Solution) -> str:
    start = [x for x in desk.options[p.id] if x.place != "wait"]
    if not start:
        a = min(desk.assessed[p.id], key=lambda a: a.index)
        return f"Cannot start yet. {a.reason}."
    if p.id in desk.holds:
        return f"You hold it back. Each week of waiting costs {usd(p.value_per_week)}."
    now = desk.solve(options={p.id: start})
    text = (f"Starting it now would cost {usd(now.cost - best.cost)} a week more than waiting." if now
            else "No plan fits with it started.")
    cures = []
    for name in desk.capacity():
        s = desk.without_limit(name)
        if s and next(o for o in s.options if o.product == p.id).place != "wait":
            cures.append(LIMIT_NAME.get(name, f"{name} nodes"))
    return text + (f" It would start with more {' or more '.join(cures)}." if cures else "")


LIMIT_NAME = {"hours": "review hours", "spend": "outside spend"}


def worth(desk: Desk, best: Solution) -> list[dict]:
    """Solve again with a little more of each limit: the drop in weekly cost is what that limit is worth."""
    out, cap = [], desk.capacity()
    steps = [(g.id, g.per_node, f"1 more {g.id} node") for g in desk.r.gpus]
    steps += [("hours", n, f"{n} more review hours") for n in STEPS["hours"]]
    steps += [("spend", n, f"{usd(n)} more outside spend") for n in STEPS["spend"]]
    for name, more, label in steps:
        s = desk.solve({name: cap[name] + more}, tidy=True)
        out.append({"limit": name, "label": label, "worth": best.cost - s.cost if s else 0,
                    "changes": moves(desk, best, s) if s and s.cost < best.cost else []})
    return out


def step(old: str, new: str) -> str:
    """Only what changes, so that a list of moves can be read at a glance."""
    if new == "Wait":
        return "waits"
    if old == "Wait":
        return f"starts on {new}"
    before, after = old.split(", "), new.split(", ")
    gone = {"rented": "back on your own GPUs", "prompt cache": "no prompt cache"}
    return "now " + ", ".join([x for x in after if x not in before]
                                     + [gone[x] for x in before if x in gone and x not in after])


def moves(desk: Desk, a: Solution, b: Solution, skip: str = "") -> list[str]:
    names, after = {p.id: p.name for p in desk.r.products}, {o.product: o for o in b.options}
    return [f"{names[o.product]} {step(choice(desk, o), choice(desk, after[o.product]))}" for o in a.options
            if o.id != after[o.product].id and o.product != skip]


def tests_next(desk: Desk, best: Solution) -> list[dict]:
    """Which missing test is worth running: solve as if it had passed."""
    out = []
    for p in desk.r.products:
        if p.id in desk.holds:
            continue
        for a in desk.assessed[p.id]:
            fixable = a.status == UNCLEAR and "likely a real loss" not in a.reason
            missing = a.status == UNTESTED and (a.size or a.hosted_cost)
            if not fixable and not missing:
                continue
            s = desk.solve(options={p.id: desk.options_for(p, trust=a.index)})
            gain = best.cost - s.cost if s else 0
            out.append({"product": p.id, "name": p.name, "setup": a.index, "label": a.label, "reason": a.reason,
                        "worth": gain})
    return sorted(out, key=lambda t: -t["worth"])


def no_plan(desk: Desk) -> dict:
    stuck = [p for p in desk.r.products if not desk.options[p.id]]
    if stuck:
        return {"text": "No plan: " + "; ".join(f"{p.name} is live and none of its setups may serve" for p in stuck) + ".",
                "cures": [f"{p.name}: {a.label}. {a.reason}." for p in stuck for a in desk.assessed[p.id]]}
    cures = []
    for name, have in desk.capacity().items():
        s = desk.solve({name: inf}, minimise=name)
        if s:
            need = sum(usage(o, name) for o in s.options)
            cures.append(f"{amount(name, need)} in place of {amount(name, have)}")
    if desk.holds and desk.solve(holds={}):
        cures.append("release the choices you hold")
    return {"text": "No plan fits. The live products alone need more than these limits allow.",
            "cures": cures or ["No single limit is enough. Raise two of them, or release a held choice."]}


def consequences(review: Review, product_id: str) -> list[dict]:
    """What each choice for one product does to everyone else."""
    desk = Desk(review)
    p = next(p for p in review.products if p.id == product_id)
    holds = _without(desk, p)
    free = desk.solve(holds=holds, tidy=True)
    out = []
    for o in desk.options[p.id]:
        s = free if free and o in free.options else desk.solve(holds={**holds, p.id: o.id}, tidy=True)
        out.append({"option": o.id, "setup": o.setup, "place": o.place, "choice": choice(desk, o), "spend": o.spend,
                    "hours": o.hours, "fits": s is not None, "extra": s.cost - free.cost if s and free else None,
                    "others": moves(desk, free, s, p.id) if s and free else []})
    return out


def proof(c: dict) -> str:
    """One checked group in words: what was measured and how bad the change can plausibly be."""
    if c["verdict"] == "same":
        return f"{c['name']} {c['after']:.1f}% on {c['cases']:,} cases"
    return (f"{c['name']} {c['before']:.1f}% to {c['after']:.1f}% on {c['cases']:,} cases, worst plausible drop "
            f"{max(0, -c['low']):.1f} of {c['margin']:g} allowed")


def record(review: Review) -> str:
    r = build(review)
    plan, desk_gpus = r["plans"][2], {g.id for g in review.gpus}
    names = {p.id: p for p in review.products}
    lines = [f"# Serving decision, week of {review.as_of:%B} {review.as_of.day}, {review.as_of.year}", "", f"Input fingerprint: `{r['fingerprint']}`", ""]
    if r["problem"]:
        return "\n".join([*lines, r["problem"]["text"], "", *(f"- {c}" for c in r["problem"]["cures"]), ""])
    cost = (f"Weekly cost {usd(plan['cost'])}: {usd(plan['spend'])} outside spend, {usd(plan['delay'])} from launches "
            "that wait.")
    lines += [cost, "", "## Decisions", ""]
    for a in r["advice"]:
        setup = "" if a["place"] == "wait" else f", {a['choice']}"
        held = " (held by you)" if a["held"] else ""
        lines.append(f"- **{names[a['id']].name}** ({names[a['id']].owner}, risk tier {names[a['id']].tier}): "
                     f"{a['action'].lower()}{setup}{held}. {a['why']}" + (f" Smaller but blocked: {a['blocked']}" if a["blocked"] else ""))
    lines += ["", "## Limits", ""]
    lines += [f"- {g['id']}: {g['used']:g} of {g['have']:g}" for g in plan["gpus"]]
    lines += [f"- Review hours: {plan['hours']} of {plan['hours_have']}",
              f"- Outside spend: {usd(plan['spend'])} of {usd(plan['spend_have'])}", "",
              "## Reviews that must finish before the switch", ""]
    todo = [(names[a["id"]].name, a["hours"]) for a in r["advice"] if a["status"] == SIGNOFF]
    lines += [f"- [ ] {n}: {h} h. Reviewer and date:" for n, h in todo] or ["- None"]
    lines += ["", "## Proof behind each choice", ""]
    for a in r["advice"]:
        chosen = next((s for s in r["setups"][a["id"]] if s["index"] == a["setup"]), None)
        if chosen:
            lines.append(f"- {names[a['id']].name}, {chosen['label']}: {'; '.join(map(proof, chosen['checks']))}.")
    lines += ["", "## Kept out", ""]
    out = [f"- {names[pid].name}, {s['label']}: {s['reason']}." for pid, rows in r["setups"].items() for s in rows
           if s["status"] not in MAY_SERVE]
    lines += out or ["- None"]
    lines += ["", "## What more would buy", ""]
    lines += [f"- {w['label']}: {usd(w['worth'])} a week" + (", before the cost of the node" if w["limit"] in desk_gpus else "")
              for w in r["worth"]]
    return "\n".join([*lines, ""])
