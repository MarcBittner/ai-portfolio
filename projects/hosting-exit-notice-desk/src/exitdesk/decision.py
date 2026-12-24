"""Prices the three answers to the notice question, says which are safe, and tests each move that could change it."""
from calendar import monthrange
from datetime import date, timedelta
from functools import cache
from math import floor

import numpy as np

from .model import SITE_LABEL, SITES, SKILL_LABEL, SKILLS, Extra, Plan
from .schedule import HORIZON_WEEKS, NEVER, Schedule, free_people, simulate

SEARCH_RUNS = 300
SEARCH_GAIN = 1000
WEEKS_PER_MONTH = 52 / 12
OPTION_LABEL = {
    "notice": "Send notice, leave at term end",
    "extend": "Send notice and buy the extension",
    "renew": "Send nothing, let it renew",
}


def runs_for(plan: Plan) -> int:
    return 2000 if len(plan.environments) <= 10 else 1000


@cache
def add_months(day: date, months: int) -> date:
    year, month = divmod(day.year * 12 + day.month - 1 + months, 12)
    month += 1
    last = monthrange(year, month)[1]
    at_month_end = day.day == monthrange(day.year, day.month)[1]
    return date(year, month, last if at_month_end else min(day.day, last))


def months_after(end: date, day: date) -> int:
    """Contract months begun after `end`. A begun month is billed whole."""
    months = 0
    while add_months(end, months) < day:
        months += 1
    return months


def _aws_usage(plan: Plan, s: Schedule) -> np.ndarray:
    """AWS usage per commitment year and run."""
    ends = [y.end for y in plan.aws.years]
    begins = [plan.monday, *(e + timedelta(days=1) for e in ends[:-1])]
    usage = np.zeros((len(ends), len(s.last_cut)))
    build = plan.aws.build_share_pct / 100
    for y, (begin, end) in enumerate(zip(begins, ends, strict=True)):
        inside = [begin <= plan.monday + timedelta(weeks=w) <= end for w in range(HORIZON_WEEKS)]
        upto = np.concatenate([[0], np.cumsum(inside)])
        usage[y] = plan.aws.baseline_monthly / WEEKS_PER_MONTH * upto[-1]
        for env in plan.environments:
            weekly = env.aws_monthly / WEEKS_PER_MONTH
            live_from = np.minimum(s.cut[env.name] + 1, NEVER)
            building = upto[live_from] - upto[s.start[env.name]]
            usage[y] += weekly * (build * building + upto[NEVER] - upto[live_from])
    usage[0] += plan.aws.spent_to_date
    return usage


def _move_costs(plan: Plan, s: Schedule) -> np.ndarray:
    weeks = np.minimum(s.last_cut + 1, NEVER)
    cost = np.zeros(len(weeks))
    for work in plan.work:
        if work.paused:
            cost += work.cost_per_week * weeks
    for extra in plan.extra:
        rate = plan.contractors.us_weekly if extra.site == "us" else plan.contractors.india_weekly
        cost += rate * np.maximum(0, weeks - plan.contractors.lead_weeks)
    return cost + sum(e.freeze_credit for e in plan.environments if e.freeze_lifted)


def evaluate(plan: Plan, runs: int | None = None, seed: int = 7) -> tuple[dict, Schedule]:
    s = simulate(plan, runs or runs_for(plan), seed)
    h = plan.hosting
    off = np.max([s.off_days(e) for e in plan.environments], axis=0)
    never = s.unfinished
    commitment = np.array([[y.commitment] for y in plan.aws.years])
    usage = _aws_usage(plan, s)
    aws_bill = np.maximum(usage, commitment).sum(axis=0)
    moves = _move_costs(plan, s)
    late_notice = plan.as_of > h.notice_due

    options = []
    for key, months, extra_pct in (("notice", 0, 0), ("extend", h.extension_months, h.extension_premium_pct),
                                   ("renew", h.renewal_months, h.renewal_uplift_pct)):
        paid_to = add_months(h.term_end, months)
        bounds = np.array([(add_months(paid_to, k) - plan.monday).days for k in range(80)])
        over = np.searchsorted(bounds, off, side="left")
        dark = float((never | (over > h.holdover_max_months)).mean())
        fixed = months * h.monthly_fee * (1 + extra_pct / 100)
        holdover = over * h.monthly_fee * h.holdover_pct / 100
        total = fixed + holdover + aws_bill + moves
        in_time = float((~never & (over == 0)).mean())
        too_late = late_notice and key != "renew"
        too_risky = dark * 100 > plan.dark_tolerance_pct
        if too_late:
            why = f"The notice date, {day_text(h.notice_due)}, has passed. The contract renews by itself."
        elif too_risky:
            why = (f"In {per_hundred(dark, plan.dark_tolerance_pct)} clients still run on the old platform when the supplier may "
                   f"switch it off, so they go dark. Your limit is {plan.dark_tolerance_pct:g} of 100.")
        elif key == "notice":
            why = "Nothing is paid ahead. Each month begun after the term costs the holdover rate."
        else:
            why = f"{'Bought with the notice. ' if key == 'extend' else ''}Paid to {day_text(paid_to)} whether you need it or not."
        options.append({
            "key": key, "label": OPTION_LABEL[key], "paid_to": paid_to.isoformat(),
            "goes_dark": add_months(paid_to, h.holdover_max_months).isoformat(),
            "fixed": round(fixed), "holdover": round(float(holdover.mean())),
            "expected": round(float(total.mean())), "bad_case": round(float(np.percentile(total, 90))),
            "in_time": in_time, "dark": dark, "allowed": not (too_late or too_risky), "why": why,
        })
    allowed = [o for o in options if o["allowed"]]
    best = min(allowed, key=lambda o: o["expected"]) if allowed else None
    core = {
        "choice": best["key"] if best else None,
        "cost": best["expected"] if best else None,
        "in_time": options[0]["in_time"],
        "options": options,
        "finish": {"p50": _date_at(plan, off, never, 50), "p90": _date_at(plan, off, never, 90)},
        "aws": [{"end": y.end.isoformat(), "commitment": round(y.commitment), "usage": round(float(usage[i].mean())),
                 "shortfall": round(float(np.maximum(0, y.commitment - usage[i]).mean()))}
                for i, y in enumerate(plan.aws.years)],
        "aws_bill": round(float(aws_bill.mean())), "move_costs": round(float(moves.mean())),
    }
    return core, s


def _date_at(plan: Plan, days: np.ndarray, never: np.ndarray, pct: int) -> str | None:
    order = np.where(never, 10**6, days)
    value = int(np.percentile(order, pct, method="higher"))
    return None if value == 10**6 else (plan.monday + timedelta(days=value)).isoformat()


def day_text(day: date | str | None) -> str:
    if day is None:
        return "not within three years"
    day = date.fromisoformat(day) if isinstance(day, str) else day
    return f"{day.day} {day:%b %Y}"


def per_hundred(share: float, limit: float | None = None) -> str:
    n = round(share * 100, 6)
    if 0 < n < 0.5:
        return "fewer than 1 of 100 runs"
    if 99.5 <= n < 100:
        return "more than 99 of 100 runs"
    whole = floor(n + 0.5)
    if limit is not None and (whole > limit) != (n > limit):
        return f"{n:g} of 100 runs"
    return f"{whole} of 100 runs"


def money(amount: float) -> str:
    sign = "-" if amount < 0 else ""
    size = abs(amount)
    if size >= 999_500:
        return f"{sign}${floor(size / 1e4 + 0.5) / 100:.2f}M"
    return f"{sign}${floor(size / 1e3 + 0.5)}k" if size >= 1000 else f"{sign}${floor(size + 0.5)}"


def candidate_moves(plan: Plan) -> list[tuple[dict, Plan]]:
    out = []
    for i, work in enumerate(plan.work):
        if work.can_pause and not work.paused:
            p = plan.model_copy(deep=True)
            p.work[i].paused = True
            out.append(({"kind": "pause", "target": work.name, "label": f"Pause {work.name}"}, p))
    for i, env in enumerate(plan.environments):
        if env.freezes and not env.freeze_lifted:
            p = plan.model_copy(deep=True)
            p.environments[i].freeze_lifted = True
            out.append(({"kind": "lift", "target": env.name,
                         "label": f"Ask {env.name} to allow a cutover in its freeze"}, p))
    if len(plan.extra) < 12:
        for skill in SKILLS:
            for site in SITES:
                p = plan.model_copy(deep=True)
                p.extra.append(Extra(skill=skill, site=site))
                out.append(({"kind": "hire", "target": f"{site}:{skill}",
                             "label": f"Add one {SITE_LABEL[site]} {SKILL_LABEL[skill]} contractor"}, p))
    return out


def _moves(plan: Plan, base: dict) -> list[dict]:
    rows = []
    for move, changed in candidate_moves(plan):
        after, _ = evaluate(changed)
        known = after["cost"] is not None and base["cost"] is not None
        rows.append({
            **move, "saves": base["cost"] - after["cost"] if known else None,
            "in_time_after": after["in_time"], "in_time_change": after["in_time"] - base["in_time"],
            "choice_after": after["choice"], "changes_answer": after["choice"] != base["choice"],
            "price": after["move_costs"] - base["move_costs"],
        })
    # With no safe option today there is no cost to compare: a move that opens one comes first.
    return sorted(rows, key=lambda m: (m["saves"] is None and m["choice_after"] is None, -(m["saves"] or 0)))


def _clients(plan: Plan, s: Schedule) -> list[dict]:
    offs = {e.name: s.off_days(e) for e in plan.environments}
    last = np.max(list(offs.values()), axis=0)
    term = (plan.hosting.term_end - plan.monday).days
    rows = []
    for env in plan.environments:
        never = s.cut[env.name] == NEVER
        cut_day = s.cut[env.name] * 7 + 5
        no_start = s.start[env.name] == NEVER
        rows.append({
            "name": env.name,
            "start": _date_at(plan, s.start[env.name] * 7, no_start, 50),
            "cut_p50": _date_at(plan, cut_day, never, 50), "cut_p90": _date_at(plan, cut_day, never, 90),
            "off_p50": _date_at(plan, offs[env.name], never, 50), "off_p90": _date_at(plan, offs[env.name], never, 90),
            "in_time": float((~never & (offs[env.name] <= term)).mean()),
            "last_out": float((offs[env.name] == last).mean()),
            "frozen": float(s.waited[env.name].mean()),
        })
    return rows


def _capacity(plan: Plan) -> list[dict]:
    free = free_people(plan)[0]
    rows = []
    for k, skill in enumerate(SKILLS):
        pool = getattr(plan.team, skill)
        for i, site in enumerate(SITES):
            rows.append({
                "skill": SKILL_LABEL[skill], "site": SITE_LABEL[site], "people": getattr(pool, site),
                "run": getattr(pool, f"run_{site}"),
                "work": sum(getattr(getattr(w, site), skill) for w in plan.work if not w.paused and w.end >= plan.as_of),
                "free": int(free[i, k]),
            })
    return rows


def _reasons(plan: Plan, core: dict, paper: dict, clients: list[dict]) -> list[str]:
    h = plan.hosting
    slips = [f.actual / f.planned for f in plan.finished]
    term = day_text(h.term_end)
    on_paper = paper["finish"]["p50"]
    first = ((f"On paper the last client is off on {day_text(on_paper)} and the term ends on {term}. " if on_paper else
              "Even on paper this plan does not get every client off within three years. ") +
             f"Your {len(slips)} finished moves took {np.mean(slips):.2f} times their plan on average. "
             f"At that pace everyone is off by {term} in {per_hundred(core['in_time'])}.")
    out = [first]
    notice = core["options"][0]
    if core["choice"] != "notice":
        out.append(f"Notice alone is ruled out. {notice['why']}" if not notice["allowed"] else
                   f"Notice alone is safe but dearer: it costs {money(notice['expected'] - (core['cost'] or 0))} more "
                   "once the holdover months are counted.")
    late = max(clients, key=lambda c: c["last_out"])
    line = f"{late['name']} holds the date: it is the last one off in {per_hundred(late['last_out'])}."
    if late["frozen"] >= 0.05:
        line += f" In {per_hundred(late['frozen'])} it is ready but stuck in its own change freeze."
    out.append(line)
    short = next((y for y in core["aws"] if y["shortfall"] > 0.01 * y["commitment"]), None)
    if short:
        out.append(f"AWS usage is expected to miss the commitment for the year to {day_text(short['end'])} by "
                   f"{money(short['shortfall'])}. You pay that anyway, so AWS savings in that year do not lower the bill.")
    return out


def _warnings(plan: Plan) -> list[str]:
    out = []
    if len(plan.finished) < 8:
        out.append(f"Only {len(plan.finished)} finished moves: the chances below rest on thin evidence.")
    for row in _capacity(plan):
        if row["free"] < 0:
            out.append(f"{row['site']} {row['skill']} is promised twice: {row['people']} people, "
                       f"{row['run'] + row['work']} needed before any client move.")
    return out


def decide(plan: Plan) -> dict:
    core, s = evaluate(plan)
    on_plan = plan.model_copy(deep=True)
    for f in on_plan.finished:
        f.actual = f.planned
    paper, _ = evaluate(on_plan, runs=1)
    clients = _clients(plan, s)
    result = {
        **core, "runs": runs_for(plan), "days_left": (plan.hosting.notice_due - plan.as_of).days,
        "paper": {"choice": paper["choice"], "finish": paper["finish"]["p50"]},
        "clients": clients, "capacity": _capacity(plan), "blocked": s.blocked, "warnings": _warnings(plan),
        "reasons": _reasons(plan, core, paper, clients), "moves": _moves(plan, core),
    }
    result["note"] = _note(plan, result)
    return result


def _note(plan: Plan, r: dict) -> str:
    chosen = next((o for o in r["options"] if o["key"] == r["choice"]), None)
    lines = [f"DECISION NOTE, {day_text(plan.as_of)}", "Old hosting contract: do we send notice?", ""]
    if chosen:
        lines += [f"Recommendation: {chosen['label']}.",
                  f"Decide by {day_text(plan.hosting.notice_due)}. This pays the contract to {day_text(chosen['paid_to'])}.",
                  f"Expected cost {money(chosen['expected'])}. One run in ten costs {money(chosen['bad_case'])} or more."]
    else:
        lines.append("Recommendation: none. No option is safe with this plan.")
    lines += ["", "Why", *(f"- {x}" for x in [*r["blocked"], *r["reasons"]]), "", "The options"]
    for o in r["options"]:
        lines.append(f"- {o['label']}: expected {money(o['expected'])}, bad case {money(o['bad_case'])}. {'' if o['allowed'] else 'Ruled out. '}{o['why']}")
    taken = [f"{w.name} is paused, at ${w.cost_per_week:,.0f} a week." for w in plan.work if w.paused]
    taken += [f"{e.name} allows a cutover in its freeze, for a credit of {money(e.freeze_credit)}."
              for e in plan.environments if e.freeze_lifted]
    taken += [f"One {SITE_LABEL[x.site]} {SKILL_LABEL[x.skill]} contractor joins." for x in plan.extra]
    lines += ["", "This rests on", *(f"- {t}" for t in taken)]
    lines += [f"- Clients move in this order: {', '.join(e.name for e in plan.environments)}."]
    flips = [m for m in r["moves"] if m["changes_answer"] and m["choice_after"]]
    if flips:
        lines += ["", "What would change the answer"]
        lines += [f"- {m['label']}: the answer becomes \"{OPTION_LABEL[m['choice_after']]}\"." for m in flips[:4]]
    lines += ["", ("Costs are what the old contract takes after the term ends, the AWS bill of the listed commitment years, "
                   "and the price of the changes above. "
                   f"{r['runs']:,} simulated runs.")]
    return "\n".join(lines)


def _score(core: dict) -> float:
    if core["cost"] is not None:
        return core["cost"]
    return 1e13 * (1 + min(o["dark"] for o in core["options"]))


def improve(plan: Plan) -> dict:
    """Local search over the client order and the work that may be paused: the moves that need nobody else's yes."""
    limit = 3000 // max(6, len(plan.environments))
    best, spent = plan, 1
    best_score = _score(evaluate(plan, SEARCH_RUNS, seed=11)[0])
    while spent < limit:
        round_best = None
        for candidate in _neighbours(best):
            spent += 1
            score = _score(evaluate(candidate, SEARCH_RUNS, seed=11)[0])
            if score < best_score - SEARCH_GAIN and (round_best is None or score < round_best[0]):
                round_best = (score, candidate)
            if spent >= limit:
                break
        if round_best is None:
            break
        best_score, best = round_best
    # Checked on other runs than the ones it was chosen on, so that a lucky draw is not sold as a gain.
    before, after = evaluate(plan)[0], evaluate(best)[0]
    if _score(after) >= _score(before) - SEARCH_GAIN:
        best, after = plan, before
    keep = ("cost", "choice", "in_time")
    return {"plan": best, "steps": _steps(plan, best), "tried": spent,
            "before": {k: before[k] for k in keep}, "after": {k: after[k] for k in keep}}


def _neighbours(plan: Plan):
    n = len(plan.environments)
    reach = n if n <= 10 else 3  # long lists: small steps, so that a round still ends in seconds
    seen = {tuple(e.name for e in plan.environments)}
    for i in range(n):
        for j in range(n):
            if i == j or abs(i - j) > reach or plan.environments[i].started:
                continue
            p = plan.model_copy(deep=True)
            p.environments.insert(j, p.environments.pop(i))
            order = tuple(e.name for e in p.environments)
            if order not in seen:
                seen.add(order)
                yield p
    for i, work in enumerate(plan.work):
        if work.can_pause:
            p = plan.model_copy(deep=True)
            p.work[i].paused = not work.paused
            yield p


def _steps(old: Plan, new: Plan) -> list[str]:
    steps = [f"{'Pause' if n.paused else 'Restart'} {n.name}"
             for o, n in zip(old.work, new.work, strict=True) if o.paused != n.paused]
    before, after = [e.name for e in old.environments], [e.name for e in new.environments]
    if before != after:
        steps.append(f"New order: {', '.join(after)}")
    return steps
