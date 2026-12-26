"""Which detection rules may act on players, and whether the analysts have the hours."""

import bisect
import itertools
import math

from .records import SIGNALS, floor

LEVELS = ("shadow", "review", "hold")
LEVEL_NAMES = {"shadow": "Log only", "review": "Open a case", "hold": "Freeze withdrawals"}
MAX_CONDITIONS = 4
LISTED = 50  # accounts of each result that go to the page


class Refused(Exception):
    def __init__(self, kind, message, offers=()):
        super().__init__(message)
        self.kind, self.offers = kind, list(offers)


def sql_for(db, conditions, part="judging"):
    first, last = getattr(db, part)
    lines = [f"week BETWEEN {first} AND {last}"]
    for c in conditions:
        if c["signal"] not in SIGNALS or c["op"] not in (">=", "<="):
            raise ValueError("unknown signal or comparison")
        lines.append(f"{c['signal']} {c['op']} {_literal(c['value'])}")
    return "SELECT account FROM accounts\nWHERE " + "\n  AND ".join(lines)


def _literal(value):
    value = float(value)
    return str(int(value)) if value == int(value) else repr(value)


def measure(db, conditions, part="judging"):
    sql = sql_for(db, conditions, part)
    fields = ["account", "week", "verdict", "appeal", *SIGNALS, "taken_usdt", "withdrew_after_h"]
    rows = db.execute(f"SELECT {', '.join(fields)} FROM accounts WHERE account IN ({sql}) ORDER BY rowid")
    accounts = [dict(zip(fields, row, strict=True)) for row in rows]
    for a in accounts:
        a["result"] = {"": "unchecked", "cleared": "cleared"}.get(
            a["verdict"], "cleared" if a["appeal"] == "overturned" else "cheat")
    right = sum(a["result"] == "cheat" for a in accounts)
    wrong = sum(a["result"] == "cleared" for a in accounts)
    overturned = sum(a["appeal"] == "overturned" for a in accounts)
    return {"right": right, "wrong": wrong, "unchecked": len(accounts) - right - wrong,
            "first_right": right + overturned, "first_wrong": wrong - overturned, "overturned": overturned,
            "floor": floor(right, right + wrong), "accounts": accounts}


def _listed(proof):
    """The proof as the page shows it: full counts, and the first accounts of each result."""
    if not proof:
        return None
    left, short = dict.fromkeys(("cheat", "cleared", "unchecked"), LISTED), []
    for account in proof["accounts"]:
        if left[account["result"]]:
            left[account["result"]] -= 1
            short.append(account)
    return {**proof, "accounts": short}


def clean_cases_needed(right, checked, bar):
    """How many more cases, each one confirmed, would lift the proof to the bar."""
    def enough(more):
        return (floor(right + more, checked + more) or 0) >= bar

    high = 1
    while not enough(high):
        high *= 2
    return 0 if enough(0) else bisect.bisect_left(range(high + 1), True, key=enough)


def step_back(right, checked, bar):
    """How many cleared cases, with no new confirmed one, take the proof under the bar."""
    k = 0
    while floor(right, checked + k) >= bar:
        k += 1
    return k


def saved(account, level, open_wait_h):
    if account["result"] != "cheat" or level == "shadow":
        return 0.0
    left = account["withdrew_after_h"]
    gone = level == "review" and left is not None and left <= open_wait_h
    return 0.0 if gone else account["taken_usdt"] or 0.0


def money(accounts, level, open_wait_h):
    return sum(saved(a, level, open_wait_h) for a in accounts)


def _bars(settings):
    return {"hold": settings["hold_bar"] / 100, "review": settings["review_bar"] / 100}


def proven_level(low, bars):
    if low is None:
        return "shadow"
    return next((level for level in ("hold", "review") if low >= bars[level]), "shadow")


def lower_of(a, b):
    return LEVELS[min(LEVELS.index(a), LEVELS.index(b))]


def _case(rule, proof, level, wait):
    """What a rule adds at a level: hours and money per flagged account."""
    if level == "shadow":
        return {}
    return {a["account"]: (rule["hours_per_case"], saved(a, level, wait)) for a in proof["accounts"]}


def together(cases, weeks):
    """An account flagged by two rules is one case: the longer time, and its money once."""
    hours, kept = {}, {}
    for case in cases:
        for account, (h, m) in case.items():
            hours[account] = max(hours.get(account, 0), h)
            kept[account] = max(kept.get(account, 0), m)
    return round(sum(hours.values()) / weeks, 2), round(sum(kept.values()) / weeks, 2)


def problem_with(db, conditions):
    if not conditions:
        return "This rule has no condition. Add one, or it would flag everyone."
    missing = sorted({c["signal"] for c in conditions} - db.columns)
    if missing:
        return f"Your file has no column for: {', '.join(missing)}. This rule cannot be judged on it."
    return None


def _views(db, settings, rules):
    """Per rule: the draft as it would be signed, and the running version."""
    bars, wait, views = _bars(settings), settings["open_wait_h"], []
    for rule in rules:
        view = {"rule": rule, "problem": problem_with(db, rule["draft"]), "proof": None, "proven": "shadow",
                "best": "shadow", "case": {}, "running_case": {}, "running_proven": None}
        if not view["problem"]:
            view["proof"] = measure(db, rule["draft"])
            view["proven"] = proven_level(view["proof"]["floor"], bars)
            view["best"] = lower_of(view["proven"], rule["asked"])
            view["case"] = _case(rule, view["proof"], view["best"], wait)
        run = rule["running"]
        view["changed"] = bool(run) and run["conditions"] != rule["draft"]
        if run and not problem_with(db, run["conditions"]):
            proof = measure(db, run["conditions"])
            view["running_proven"] = proven_level(proof["floor"], bars)
            view["running_case"] = _case(rule, proof, run["level"], wait)
        views.append(view)
    return views


def _best_plan(views, capacity, weeks):
    """Try each combination of the proven rules: most money first, then fewest hours."""
    able = [i for i, v in enumerate(views) if v["best"] != "shadow"]
    best = (0.0, 0.0, ())
    for size in range(1, len(able) + 1):
        for chosen in itertools.combinations(able, size):
            hours, kept = together([views[i]["case"] for i in chosen], weeks)
            if hours <= capacity and (kept, -hours) > (best[0], -best[1]):
                best = (kept, hours, chosen)
    return best


def assess(db, settings, rules):
    weeks, capacity = db.judging_weeks, settings["analysts"] * settings["case_hours"]
    views = _views(db, settings, rules)
    kept, hours, chosen = _best_plan(views, capacity, weeks)
    now_hours, now_money = together([v["running_case"] for v in views], weeks)
    out = []
    for i, view in enumerate(views):
        proof, rule = view["proof"], view["rule"]
        # A rule that may only log still shows what opening its cases would cost.
        level = view["best"] if view["best"] != "shadow" else "review"
        alone = _case(rule, proof, level, settings["open_wait_h"]) if proof else {}
        rule_hours, rule_money = together([alone], weeks)
        fits = together([alone, *(views[j]["case"] for j in chosen)], weeks)[0] <= capacity
        run_hours, run_money = together([view["running_case"]], weeks)
        out.append({
            "id": rule["id"], "problem": view["problem"], "proven": view["proven"], "best": view["best"],
            "changed": view["changed"], "proof": _listed(proof), "hours": rule_hours, "money": rule_money,
            "running_hours": run_hours, "running_money": run_money,
            "sql": None if view["problem"] else sql_for(db, rule["draft"]),
            "advice": _advice(view, i in chosen, settings, rule_hours, capacity, fits),
        })
    return {"capacity": capacity, "rules": out,
            "now": {"hours": now_hours, "money": now_money},
            "plan": {"hours": hours, "money": kept, "ids": [rules[i]["id"] for i in chosen]},
            "records": {"accounts": db.size, "learning": db.learning, "judging": db.judging, "weeks": weeks}}


def pct(share):
    return f"{math.floor(share * 1000) / 10:g}%"


def plural(n, one, many=None):
    return f"{n} {one if n == 1 else many or one + 's'}"


def _proof_words(proof):
    checked = proof["right"] + proof["wrong"]
    if not checked:
        return "None of the flagged accounts has a closed case"
    return f"{proof['right']} of {checked} checked players were cheating"


def _advice(view, in_plan, settings, hours, capacity, fits):
    rule, proof, best, run = view["rule"], view["proof"], view["best"], view["rule"]["running"]
    if view["problem"]:
        return {"action": "blocked", "level": None, "why": view["problem"]}
    bars, words = _bars(settings), _proof_words(proof)
    checked = proof["right"] + proof["wrong"]
    low = f", so at least {pct(proof['floor'])} is proven" if checked else ""
    steady = run and not view["changed"]
    if best == "shadow":
        why = f"{words}{low}. Opening a case needs {pct(bars['review'])}."
        return {"action": "stop" if steady else "fix", "level": None, "why": why}
    if not in_plan:
        why = (f"{words}, but its {round(hours, 1):g} case hours a week do not fit. "
               f"Other rules protect more money in the {capacity:g} hours you have.")
        if fits:
            why = f"{words}, but it adds no money that the other rules do not already keep."
        if proof["wrong"] and best != rule["asked"] and not steady:
            return {"action": "fix", "level": None, "why": f"It hit {plural(proof['wrong'], 'innocent player')}. {why}"}
        return {"action": "stop" if steady else "wait", "level": None, "why": why}
    if steady and run["level"] == best:
        return {"action": "keep", "level": best, "why": f"{words}{low}."}
    if steady and LEVELS.index(run["level"]) > LEVELS.index(best):
        return {"action": "lower", "level": best,
                "why": f"{words}{low}. {LEVEL_NAMES[run['level']]} needs {pct(bars[run['level']])}."}
    why = f"{words}{low}."
    if best != rule["asked"]:
        why += f" {LEVEL_NAMES[rule['asked']]} needs {pct(bars[rule['asked']])}. {_missing(proof, bars[rule['asked']])}"
    return {"action": "release", "level": best, "why": why}


def _missing(proof, bar):
    more = clean_cases_needed(proof["right"], proof["right"] + proof["wrong"], bar)
    if proof["wrong"]:
        return f"It hit {plural(proof['wrong'], 'innocent player')}: tighten it, or check {more} more without a miss."
    return f"{plural(more, 'more checked case')} without a miss would prove it."


def sign_off(db, settings, rules, rule_id, level):
    views = _views(db, settings, rules)
    view = next((v for v in views if v["rule"]["id"] == rule_id), None)
    if view is None or level not in ("review", "hold"):
        raise Refused("input", "That rule or level is not on the desk.")
    if view["problem"]:
        raise Refused("input", view["problem"])
    rule, proof, bars = view["rule"], view["proof"], _bars(settings)
    checked = proof["right"] + proof["wrong"]
    if LEVELS.index(view["proven"]) < LEVELS.index(level):
        low = f"at least {pct(proof['floor'])} right is proven" if checked else "nothing is proven yet"
        raise Refused("proof", f"Not signed. {_proof_words(proof)}: {low}, and “{LEVEL_NAMES[level]}” needs "
                               f"{pct(bars[level])}. {_missing(proof, bars[level])}")
    weeks, capacity = db.judging_weeks, settings["analysts"] * settings["case_hours"]
    before, _ = together([v["running_case"] for v in views], weeks)
    mine = _case(rule, proof, level, settings["open_wait_h"])
    others = [v for v in views if v is not view]
    after, _ = together([mine, *(v["running_case"] for v in others)], weeks)
    if after > capacity and after > before:
        offers = []
        for other in others:
            rest, _ = together([mine, *(v["running_case"] for v in others if v is not other)], weeks)
            if other["running_case"] and rest <= capacity:
                hours, kept = together([other["running_case"]], weeks)
                offers.append({"id": other["rule"]["id"], "name": other["rule"]["name"], "hours": hours, "money": kept})
        offers.sort(key=lambda o: o["money"])
        tail = "Turn one of these off first:" if offers else "No single live rule frees enough: add hours or tighten it."
        raise Refused("hours", f"Not signed. The live rules and this one need {after:g} case hours a week, "
                               f"and your team has {capacity:g}. {tail}", offers)
    return {"running": {"level": level, "conditions": rule["draft"]},
            "note": _note(db, settings, rule, proof, level, after, capacity)}


def _note(db, settings, rule, proof, level, hours, capacity):
    checked, bar = proof["right"] + proof["wrong"], _bars(settings)[level]
    first, last = db.judging
    flagged = checked + proof["unchecked"]
    tail = "ends" if step_back(proof["right"], checked, bar) == 1 else "end"
    conditions = "\n".join(
        f"- {SIGNALS[c['signal']][0]} {'at least' if c['op'] == '>=' else 'at most'} {_literal(c['value'])}"
        f"{SIGNALS[c['signal']][1] and ' ' + SIGNALS[c['signal']][1]}" for c in rule["draft"])
    return f"""RULE SIGN-OFF: {rule['name']}
Threat: {rule['threat']}
Signed to: {LEVEL_NAMES[level]}. An analyst decides each sanction and confiscation.

Conditions (all must be true)
{conditions}

Evidence, weeks {first} to {last}
- Flagged: {plural(flagged, 'account')}. Closed cases: {checked}. Never checked: {proof['unchecked']}.
- {proof['right']} cheating, {proof['wrong']} innocent, counted after appeals ({proof['overturned']} overturned).
- Proven right: at least {pct(proof['floor'])} (95% confidence). The bar for this level is {pct(bar)}.

Workload: {hours:g} of {capacity:g} case hours a week with this rule live.

Step back
- Take it down a level when {plural(step_back(proof['right'], checked, bar), 'more case')} {tail} cleared
  with no new confirmed case. The proof is then under the bar.

Query as tested (solver_rate = 100 * solver_matches / decisions)
{sql_for(db, rule['draft'])}
"""


def _candidates(db, condition, limit):
    first, last = db.learning
    found = db.execute(
        f"SELECT DISTINCT {condition['signal']} FROM accounts WHERE week BETWEEN ? AND ? AND verdict = 'confirmed' "
        f"AND appeal != 'overturned' AND {condition['signal']} IS NOT NULL ORDER BY 1", (first, last)).fetchall()
    values = [v[0] for v in found]
    if not values:
        return [condition["value"]]
    picks = {values[round(i * (len(values) - 1) / max(1, limit - 1))] for i in range(limit)}
    up = condition["op"] == ">="
    tighter = {t for t in (_tidy(v, up) for v in picks) if (t > condition["value"]) == up}
    return sorted(tighter | {condition["value"]})


def _tidy(value, down):
    """Two significant digits, rounded so that the account it came from still matches."""
    if value == 0:
        return 0.0
    step = 10 ** (math.floor(math.log10(value)) - 1)
    return float(f"{(math.floor(value / step) if down else math.ceil(value / step)) * step:.6g}")


def suggest(db, settings, rule):
    """Tighten a rule on the learning weeks. The judging weeks are never read here.

    Of the settings that reach the bar, take the one with the fewest flagged accounts that still catches
    nine in ten of the cheats the best of them catches.
    """
    problem = problem_with(db, rule["draft"])
    if problem:
        raise Refused("input", problem)
    bar = _bars(settings)[rule["asked"]]
    limit = {1: 40, 2: 25, 3: 10}.get(len(rule["draft"]), 6)
    tried = []
    for values in itertools.product(*(_candidates(db, c, limit) for c in rule["draft"])):
        conditions = [{**c, "value": v} for c, v in zip(rule["draft"], values, strict=True)]
        where = sql_for(db, conditions, "learning").removeprefix("SELECT account FROM accounts\n")
        right, wrong, flagged = db.execute(
            "SELECT COALESCE(SUM(verdict = 'confirmed' AND appeal != 'overturned'), 0), "
            f"COALESCE(SUM(verdict = 'cleared' OR appeal = 'overturned'), 0), COUNT(*) FROM accounts {where}").fetchone()
        tried.append((right, wrong, flagged, floor(right, right + wrong) or 0, conditions))
    passing = [t for t in tried if t[3] >= bar]
    if passing:
        most = max(t[0] for t in passing)
        right, wrong, _, low, conditions = min((t for t in passing if t[0] >= 0.9 * most), key=lambda t: (t[2], -t[0]))
    else:
        right, wrong, _, low, conditions = max(tried, key=lambda t: (t[3], t[0]))
    return {"conditions": conditions, "reached": bool(passing),
            "learning": {"right": right, "wrong": wrong, "floor": low}}
