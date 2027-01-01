"""Puts the evidence, the prices and the words together for the page. Nothing is kept between requests."""
from . import model, readers, replay
from .client import ACCOUNT, ITEM, MONTHS, ORDER, ORDERS, STEPS
from .plan import Counts, Money, StepMoney, clean_orders_needed, options, upper_bound, volume_where_it_pays

NAMES = {"customer": "Customer account", "po": "Order number", "item": "Item", "quantity": "Quantity",
         "date": "Delivery date"}
PLAIN = {"customer": "Customer list lookup", "po": "Text rule", "item": "Catalogue lookup", "quantity": "Text rule",
         "date": "Text rule", "own": "Lookup or rule"}
MISTAKE = {"customer": "goods billed to the wrong account", "po": "the invoice comes back", "item": "wrong goods sent, "
           "a return and a second van", "quantity": "a short or double delivery", "date": "a missed or early drop"}
DEFAULT_MONEY = {"volume": 1400, "hourly": 32, "slip": 0.1, "model_price": 0.01}
DEFAULT_STEPS = {
    "customer": {"minutes": 1.2, "confirm": 8, "mistake": 90, "rule_keep": 40, "model_keep": 120},
    "po": {"minutes": 0.4, "confirm": 15, "mistake": 4, "rule_keep": 20, "model_keep": 120},
    "item": {"minutes": 2.0, "confirm": 20, "mistake": 85, "rule_keep": 60, "model_keep": 120},
    "quantity": {"minutes": 0.6, "confirm": 8, "mistake": 45, "rule_keep": 40, "model_keep": 120},
    "date": {"minutes": 0.5, "confirm": 15, "mistake": 4, "rule_keep": 40, "model_keep": 120},
}


def pct(x: float) -> str:
    return f"{x * 100:.1f}%"


def say_way(step: str, o: dict) -> str:
    plain = PLAIN[step]
    return {"hand": "Clerk by hand", "rule": plain, "rule+model": f"{plain}, then model", "model": "Model"}[o["shape"]]


def _route(r) -> dict:
    return {"answered": r.answered, "wrong": r.wrong, "right": r.answered - r.wrong,
            "worst": upper_bound(r.wrong, r.answered)}


def _evidence(who: str, r, of: int, mode: str, s: StepMoney, m: Money) -> str:
    """Counts first, then what they still allow, then what that risk costs against a clerk's look."""
    wrong = "none wrong" if r.wrong == 0 else f"{r.wrong} wrong"
    worst = upper_bound(r.wrong, r.answered)
    alone, confirmed = worst * s.mistake, s.confirm / 3600 * m.hourly + worst * m.slip * s.mistake
    return (f"{who} answered {r.answered} of {of}, {wrong}. So few tries still allow up to {pct(worst)} wrong. "
            f"Left alone, that risk costs €{alone:.2f} an answer; with a clerk confirming, €{confirmed:.2f}. "
            + ("So it goes in alone." if mode == "alone" else "So a clerk confirms."))


def price_step(step: str, c: Counts, s: StepMoney, m: Money, proposed: str | None = None) -> dict:
    """One step priced four ways, with the reason for the winner.

    With `proposed`, the orders are a check of that way: it can keep its place, get a clerk, or go back to hand work.
    Another way that looks cheaper on these orders is only named, because picking it here would prove nothing."""
    ways, plain = options(c, s, m), PLAIN[step]
    by = {w["shape"]: w for w in ways}
    best = min((by["hand"], by[proposed]), key=lambda w: w["per_order"]) if proposed else ways[0]
    with_model = best["shape"] == "rule+model"
    model_route, model_of = (c.rest, c.n - c.rule.answered) if with_model else (c.model, c.n)
    why, needed = [], None
    if best["rule_mode"]:
        why.append(_evidence(plain, c.rule, c.n, best["rule_mode"], s, m))
    if best["model_mode"]:
        why.append(_evidence("The model", model_route, model_of, best["model_mode"], s, m))
    if proposed and best["shape"] != proposed:
        why.append(f"{say_way(step, by[proposed])} was proposed, but on these orders it costs more than the clerk.")
    elif best["shape"] == "hand":
        other = ways[1] if ways[0]["shape"] == "hand" else ways[0]
        at = volume_where_it_pays(best["before_keep"], other["before_keep"], other["keep"])
        why.append(f"{say_way(step, other)} would pay from about {at:,} orders a month." if at else
                   f"{say_way(step, other)} costs more than it saves, at any number of orders.")
    if proposed and ways[0]["shape"] not in (best["shape"], "hand"):
        gap = best["month"] - ways[0]["month"]
        why.append(f"{say_way(step, ways[0])} would have been €{gap:,.0f} a month cheaper here. That is a reason to "
                   "propose it next, not proof.")
    elif best["shape"] == "rule":
        left = c.n - c.rule.answered
        at = volume_where_it_pays(best["before_keep"], by["rule+model"]["before_keep"], s.model_keep)
        why.append("It answers every order, so there is nothing left for a model." if not left else
                   f"Adding a model for the other {left} would pay from about {at:,} orders a month." if at else
                   f"A model for the other {left} costs more than the clerk's time it saves, at any number of orders.")
    for mode, route, who in ((best["rule_mode"], c.rule, plain.lower()), (best["model_mode"], model_route, "model")):
        if mode == "confirm" and needed is None:
            needed = {"who": who, "more": clean_orders_needed(route, s, m)}
    return {"shape": best["shape"], "rule_mode": best["rule_mode"], "model_mode": best["model_mode"],
            "hand_share": best["hand_share"], "month": best["month"], "hand_month": by["hand"]["month"],
            "clerk_minutes": best["clerk_minutes"], "options": ways, "why": why, "needed": needed,
            "rule": _route(c.rule), "rest": _route(c.rest), "model": _route(c.model), "n": c.n}


def steps_for(rules, proof, seen, money: Money, steps: dict[str, StepMoney]) -> tuple[dict, dict]:
    """(the proposal from the orders the rules were written on, the plan to use). The same while nothing is proven."""
    practice = [m for m in seen if m not in proof]
    first = {s: price_step(s, replay.counts(s, rules, practice), steps[s], money) for s in STEPS}
    if not proof:
        return first, first
    return first, {s: price_step(s, replay.counts(s, rules, proof), steps[s], money, first[s]["shape"]) for s in STEPS}


def same_way(a: dict, b: dict) -> bool:
    return all(a[k] == b[k] for k in ("shape", "rule_mode", "model_mode"))


def say_rule(r: dict) -> str:
    who = ACCOUNT[r["customer"]]["name"] if r["customer"] else "any customer"
    if r["kind"] == "date":
        return (f"When {who} writes a date in figures, read the month first" if r["enter"] == "month_first" else
                f"When {who} writes a date that reads both ways, ask the clerk")
    return (f"When {who} writes {r['written']}, ask the clerk" if r["enter"] == "ask" else
            f"When {who} writes {r['written']}, enter {r['enter']}")


def plan(rules: list[dict], opened: list[dict], money: Money, steps: dict[str, StepMoney]) -> dict:
    proof, seen = replay.months(rules, opened)
    basis = proof or seen
    before, priced = steps_for(rules, proof, seen, money, steps)
    n = sum(o["batch"] in basis for o in ORDERS)
    everywhere = {s: next(w for w in p["options"] if w["shape"] == "model") | {"model_mode": "alone"}
                  for s, p in priced.items()}
    changed = [{"step": s, "name": NAMES[s], "was": describe(s, before[s]), "now": describe(s, priced[s])}
               for s in STEPS if not same_way(before[s], priced[s])]
    out = []
    for s in STEPS:
        p = priced[s]
        out.append(p | {"id": s, "name": NAMES[s], "plain": PLAIN[s], "way": say_way(s, p), "says": describe(s, p),
                        "mistake_is": MISTAKE[s],
                        "options": [w | {"way": say_way(s, w), "says": describe(s, w)} for w in p["options"]]})
    repeated = [r | {"name": ACCOUNT[r["customer"]]["name"], "step": r["kind"]} for r in replay.repeated(rules, seen)]
    unopened = [i for i in range(len(MONTHS)) if i not in seen]
    result = {
        "months": [{"index": i, "name": name, "orders": sum(o["batch"] == i for o in ORDERS),
                    "state": "proof" if i in proof else "practice" if i in seen else "unopened"}
                   for i, name in enumerate(MONTHS)],
        "proven": bool(proof), "basis": [MONTHS[i] for i in basis], "orders": n, "steps": out, "changed": changed,
        "repeated": repeated, "unopened": unopened, "rules": [{"rule": r, "says": say_rule(r)}
                                                               for r in replay.canonical(rules)],
        "totals": {
            "hand": sum(p["hand_month"] for p in priced.values()), "plan": sum(p["month"] for p in priced.values()),
            "hand_minutes": sum(steps[s].minutes for s in STEPS),
            "plan_minutes": sum(p["clerk_minutes"] for p in priced.values()),
            "model_wrong": replay.entered_wrong(rules, basis, everywhere),
            "plan_wrong": replay.entered_wrong(rules, basis, priced)}}
    return result | {"sheet": sheet(result)}


def describe(step: str, p: dict) -> str:
    """The way and who checks it, in one line."""
    if p["shape"] == "hand":
        return "Clerk by hand"
    parts = [f"{who} answers{'' if p[key] == 'alone' else ', clerk confirms'}"
             for who, key in ((PLAIN[step], "rule_mode"), ("model", "model_mode")) if p[key]]
    if not parts:
        return "Nothing it can answer; clerk does it all"
    text = "; then ".join(parts) + ("" if p["hand_share"] < 0.0005 else "; clerk does what is left")
    return text[0].upper() + text[1:]


def sheet(p: dict) -> str:
    """One page the client can read and sign."""
    t = p["totals"]
    lines = ["How emailed orders will be entered", "",
             (f"Checked on {p['orders']} orders from {' and '.join(p['basis'])} that were not used to write the rules."
              if p["proven"] else
              f"Draft only. Counted on {p['orders']} orders ({', '.join(p['basis'])}) that were also used to write the rules."),
             f"Your clerks' time per order: {t['hand_minutes']:.1f} minutes today, {t['plan_minutes']:.1f} with this plan.",
             ""]
    for s in p["steps"]:
        lines.append(f"{s['name']}: {s['says']}.")
        if s["needed"] and s["needed"]["more"]:
            lines.append(f"   The clerk can stop confirming the {s['needed']['who']} after about {s['needed']['more']:,} "
                         "more answers with no mistake.")
    if p["rules"]:
        lines += ["", "House rules we learned from your desk:"] + [f"- {r['says']}." for r in p["rules"]]
    return "\n".join(lines)


def try_rule(rules, rule, opened, money, steps) -> dict:
    _, seen = replay.months(rules, opened)
    after = [r for r in rules if (r["kind"], r["customer"], r["written"]) !=
             (rule["kind"], rule["customer"], rule["written"])] + [rule]
    step = rule["kind"]
    change = replay.compare(rules, after, step, seen)
    cost = [price_step(step, replay.counts(step, rs, seen), steps[step], money) for rs in (rules, after)]
    return {"says": say_rule(rule), "step": step, "changes": {k: [order_row(i, step, after) for i in ids]
                                                               for k, ids in change.items()},
            "orders": sum(o["batch"] in seen for o in ORDERS),
            "month_before": cost[0]["month"], "month_after": cost[1]["month"],
            "way_before": describe(step, cost[0]), "way_after": describe(step, cost[1])}


def show(step: str, value) -> str:
    if value is None:
        return ""
    if step == "customer":
        return ACCOUNT[value]["name"] if value in ACCOUNT else value
    return ", ".join(map(str, value)) if isinstance(value, list) else str(value)


def order_row(order_id: str, step: str, rules: list[dict]) -> dict:
    o, r = ORDER[order_id], replay.replay(rules)[order_id][step]
    return {"id": o["id"], "received": o["received"], "from": o["from"], "subject": o["subject"], "body": o["body"],
            "customer": ACCOUNT[o["desk"]["customer"]]["name"], "desk": show(step, o["desk"][step]),
            "rule": show(step, r["rule"]), "rule_grade": r["rule_grade"], "rule_why": r["rule_why"],
            "model": show(step, r["model"]), "model_grade": r["model_grade"], "model_why": r["model_why"]}


def order_rows(step: str, rules: list[dict], opened: list[dict]) -> list[dict]:
    proof, seen = replay.months(rules, opened)
    return [order_row(o["id"], step, rules) for o in ORDERS if o["batch"] in (proof or seen)]


def word_match(mail: dict) -> list[str] | None:
    """Stands in for the model when none is connected: the catalogue line that shares the most words, if only one does."""
    out = []
    for line, code in zip(readers.order_lines(mail["body"]), readers.written_codes(mail)):
        if not code:
            words = set(line.lower().replace("mm", " mm").split())
            words |= {w.rstrip("s") for w in words}
            score = sorted(((len(words & set(i["name"].lower().split())) / len(i["name"].split()), c)
                            for c, i in ITEM.items()), reverse=True)
            if score[0][0] < 0.99 or score[1][0] == score[0][0]:
                return None
            code = score[0][1]
        out.append(code)
    return out or None


def read_mail(mail: dict, rules, opened, money, steps, ask=model.ask) -> dict:
    """One new mail through the plan as it stands. Nothing is sent or stored."""
    proof, seen = replay.months(rules, opened)
    _, priced = steps_for(rules, proof, seen, money, steps)

    def wants_model(step, plain):
        return priced[step]["model_mode"] is not None and (priced[step]["shape"] == "model" or plain is None)

    wanted = any(wants_model(s, v) for s, (v, _) in readers.read(mail, rules).items())
    raw, note = ask(mail) if wanted else (None, "")
    ai = model.check(raw, mail, None) if raw is not None else {}
    rows, settled = [], {}
    for s in STEPS:
        account = settled.get("customer")
        plain = readers.one(s, mail, account, settled.get("item"), rules)
        value, why, who, mode = *plain, PLAIN[s], priced[s]["rule_mode"]
        if priced[s]["shape"] == "hand":
            value, why, who = None, "the plan leaves this step to the clerk", "Clerk"
        elif wants_model(s, plain[0]):
            # The connected model is not the one that was measured, so a clerk confirms whatever it says.
            mode = "confirm"
            if ai:
                value, why = model.check(raw, mail, settled.get("item"))[s]
                who = "Model"
                if s == "item" and value:
                    value, why = readers.apply_item_rules(value, readers.written_codes(mail), account, rules, why)
            elif value is None and s == "item" and (guess := word_match(mail)):
                codes = [w or g for w, g in zip(readers.written_codes(mail), guess)]
                value, why = readers.apply_item_rules(guess, codes, account, rules, "the only item with these words")
                who = "Word match (no model)"
            else:
                who = f"{who} (no model)"
        settled[s] = value
        rows.append({"id": s, "name": NAMES[s], "who": who if value is not None else "Clerk", "value": show(s, value),
                     "why": why, "state": "hand" if value is None else "alone" if mode == "alone" else "confirm"})
    return {"rows": rows, "model_used": bool(ai), "model_wanted": wanted, "note": note}


def own_step(counts: Counts, money: Money, step: StepMoney) -> dict:
    """The same pricing on counts from the reader's own project."""
    p = price_step("own", counts, step, money)
    return p | {"says": describe("own", p),
                "options": [w | {"way": say_way("own", w), "says": describe("own", w)} for w in p["options"]]}
