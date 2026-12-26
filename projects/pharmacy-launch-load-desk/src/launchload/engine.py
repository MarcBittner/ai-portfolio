"""The plan rule: teams work down a list, fixes raise limits, and a launch goes live only when every step can carry it.

One period is a week. Week 0 is the week of the plan's start date; the plan covers 26 weeks.
"""
from datetime import date, timedelta

from .model import Item, Scenario

WEEKS = 26
MAX_TRIES = 1500
SHARES = range(95, 0, -5)
EPS = 1e-9


def day(s: Scenario, week: int | None) -> str | None:
    if week is None:
        return None
    d = s.start + timedelta(weeks=week)
    return f"{d.day} {d:%b}" + ("" if d.year == s.start.year else f" {d.year}")


def week_of(s: Scenario, d: date) -> int:
    """The first Monday of the plan on or after the date."""
    return max(0, -(-(d - s.start).days // 7))


def counted(s: Scenario, i: Item) -> float:
    return (s.untested_pct if i.tested_pct is None else i.tested_pct) / 100


def schedule(s: Scenario, order: list[str]) -> tuple[dict, dict]:
    """Week each item is ready for use, and the team that finished it."""
    items = {i.id: i for i in s.items}
    left = {k: {t: e for t, e in i.effort.items() if e > EPS} for k, i in items.items()}
    ready = {k: None for k in items}
    last_team = {k: None for k in items}
    waiting = list(order)
    for w in range(WEEKS):
        if not waiting:
            break
        upkeep = {t.id: t.upkeep_pct for t in s.teams}
        for k, i in items.items():
            if i.upkeep_team and ready[k] is not None and ready[k] <= w:
                upkeep[i.upkeep_team] -= i.upkeep_cut * counted(s, i)
        free = {t.id: t.engineers * (1 - max(0.0, upkeep[t.id]) / 100) for t in s.teams}
        still = []
        for k in waiting:
            i = items[k]
            if any(ready[a] is None or ready[a] > w for a in i.after):
                still.append(k)
                continue
            need = left[k]
            for t in list(need):
                give = min(free[t], i.max_people, need[t])
                free[t] -= give
                need[t] -= give
                if need[t] <= EPS:
                    del need[t]
                    last_team[k] = t
            if need:
                still.append(k)
            else:
                ready[k] = w + 1 + i.test_weeks
        waiting = still
    for k, r in ready.items():
        if r is not None and r >= WEEKS:
            ready[k] = None
    return ready, last_team


def simulate(s: Scenario, order: list[str], hold: bool, seen: dict | None = None) -> dict:
    """`seen` lets a search skip the second half for orders that finish the same work in the same weeks."""
    items = {i.id: i for i in s.items}
    ready, last_team = schedule(s, order)
    key = (tuple(ready.values()), tuple(k for k in order if items[k].kind == "launch"))
    if seen is not None and key in seen:
        return seen[key]
    ids = [st.id for st in s.steps]
    base = [s.weekly_volume * (1 + s.growth_pct / 100) ** w for w in range(WEEKS)]
    need = [[b * st.share_pct / 100 for b in base] for st in s.steps]
    limit = [[st.limit] * WEEKS for st in s.steps]
    for k, i in items.items():
        if i.kind != "launch" and i.step and ready[k] is not None:
            row = limit[ids.index(i.step)]
            for w in range(ready[k], WEEKS):
                row[w] += i.gain * counted(s, i)
    # What is spoken for: like need, but in the last week every ramp counts at the volume it is heading for.
    spoken = [row[:] for row in need]
    safe = 1 - s.reserve_pct / 100 if hold else None

    def ramp(i: Item, start: int, share: float = 1.0) -> list[float]:
        return [0.0 if w < start else share * i.volume * min(1.0, (w - start + 1) / i.ramp_weeks) for w in range(WEEKS)]

    def blocked(i: Item, volume: list[float], start: int, final: float) -> tuple | None:
        """The first week and step that this volume would push over the safe line, now or once the ramp is done."""
        parts = [(n, i.shares.get(ids[n], 0) / 100) for n in range(len(ids))]
        for w in range(start, WEEKS):
            v = max(volume[w], final) if w == WEEKS - 1 else volume[w]
            for n, share in parts:
                if spoken[n][w] + v * share > limit[n][w] * safe + EPS * limit[n][w]:
                    return w, n, (spoken[n][w] + v * share) / limit[n][w], spoken[n][w] > limit[n][w] * safe
        return None

    launches = [items[k] for k in order if items[k].kind == "launch"]
    first, live, offer, why_not, volumes = {}, {}, {}, {}, {}
    delay_cost = 0.0
    for i in launches:
        promised = week_of(s, i.due)
        built = ready[i.id]
        start = None if built is None else max(built, promised)
        if start is not None and start >= WEEKS:
            start = None
        full = start
        if hold and start is not None:
            why_not[i.id] = blocked(i, ramp(i, start), start, i.volume)
            if why_not[i.id]:
                full = next((w for w in range(start + 1, WEEKS) if not blocked(i, ramp(i, w), w, i.volume)), None)
        volume = [0.0] * WEEKS if full is None else ramp(i, full)
        share = 0
        if start is not None and full != start:
            for pct in SHARES:
                small = [max(a, b) for a, b in zip(ramp(i, start, pct / 100), volume, strict=True)]
                if not blocked(i, small, start, i.volume * (pct / 100 if full is None else 1)):
                    offer[i.id] = pct
                    if i.small_start:
                        share, volume = pct, small
                    break
        first[i.id] = start if share else full
        live[i.id] = full
        volumes[i.id] = volume
        final = i.volume * (share / 100 if full is None else 1)
        for n, step in enumerate(ids):
            part = i.shares.get(step, 0) / 100
            if part:
                need[n] = [a + v * part for a, v in zip(need[n], volume, strict=True)]
                spoken[n] = [a + v * part for a, v in zip(spoken[n], volume, strict=True)]
                spoken[n][-1] += (final - volume[-1]) * part
        end = WEEKS if full is None else full
        none_live = (WEEKS if start is None else start) if share else end
        delay_cost += i.delay_cost * (max(0, none_live - promised)
                                      + max(0, end - max(none_live, promised)) * (1 - share / 100))

    load = [[a / b for a, b in zip(need[n], limit[n], strict=True)] for n in range(len(ids))]
    waiting, late, wait = [], 0.0, 0.0
    queue = [0.0] * len(ids)
    for w in range(WEEKS):
        for n in range(len(ids)):
            queue[n] = max(0.0, queue[n] + need[n][w] - limit[n][w])
            if queue[n] < 1e-6:
                queue[n] = 0.0
            wait = max(wait, queue[n] / limit[n][w])
        # First come, first served: whoever waits at the end of the week came most recently. Only the step with the
        # most late prescriptions counts, so that one held up at two steps is not counted twice.
        late += max(min(need[n][w], queue[n]) for n in range(len(ids)))
        waiting.append(max(queue))
    margin = sum(sum(volumes[i.id]) * i.margin for i in launches)
    legal_weeks = sum(max(0, (WEEKS if ready[i.id] is None else ready[i.id]) - week_of(s, i.due))
                      for i in s.items if i.kind == "legal")
    late_cost = late * s.late_cost
    out = {"ready": ready, "last_team": last_team, "first": first, "live": live, "offer": offer,
           "why_not": why_not, "volumes": volumes, "load": load, "need": need, "limit": limit, "waiting": waiting, "late": late,
           "longest_wait": wait, "margin": margin, "delay_cost": delay_cost, "late_cost": late_cost,
           "net": margin - delay_cost - late_cost, "legal_weeks": legal_weeks}
    if seen is not None:
        seen[key] = out
    return out


def score(r: dict) -> tuple:
    """Smaller is better: a missed legal date, then late prescriptions, then money."""
    return r["legal_weeks"], round(r["late"]), -round(r["net"], 2)


def search(s: Scenario) -> tuple[list[str], int]:
    """Move one item at a time to where it helps most, from three different first lists, until no move helps."""
    kinds = {i.id: i.kind for i in s.items}
    listed = [i.id for i in s.items]
    starts = [listed] + [sorted(listed, key=lambda k: rank.index(kinds[k]))
                         for rank in (["legal", "fix", "launch"], ["legal", "launch", "fix"])]
    seen: dict[tuple, tuple] = {}
    same: dict[tuple, dict] = {}

    def value(order: list[str]) -> tuple:
        key = tuple(order)
        if key not in seen:
            seen[key] = score(simulate(s, order, True, same))
        return seen[key]

    best = listed
    for start in starts:
        here = start
        while len(seen) < MAX_TRIES:
            choice = here
            for a in range(len(here)):
                rest = here[:a] + here[a + 1:]
                for b in range(len(here)):
                    if b != a and len(seen) < MAX_TRIES:
                        other = rest[:b] + [here[a]] + rest[b:]
                        if value(other) < value(choice):
                            choice = other
            if choice is here:
                break
            here = choice
        if value(here) < value(best):
            best = here
    # Work the result does not need goes to the bottom, where it only gets time that nothing else can use.
    idle = can_wait(s, best, True, value(best))
    tidy = [k for k in best if k not in idle] + idle
    return (tidy if value(tidy) <= value(best) else best), len(seen)


def without(s: Scenario, gone: set[str]) -> Scenario:
    return s.model_copy(update={"items": [i for i in s.items if i.id not in gone]})


def can_wait(s: Scenario, order: list[str], hold: bool, now: tuple) -> list[str]:
    """Fixes that can all be dropped together with no change to dates, late prescriptions or money."""
    gone: set[str] = set()
    needed = {a for i in s.items for a in i.after}
    fixes = {i.id for i in s.items if i.kind == "fix"} - needed
    for k in reversed(order):
        if k in fixes and len(s.items) > len(gone) + 1:
            trial = gone | {k}
            if score(simulate(without(s, trial), [o for o in order if o not in trial], hold)) <= now:
                gone = trial
    return [k for k in order if k in gone]


def state(s: Scenario, r: dict, k: str) -> str:
    """The start of a launch in a few words, used to compare two plans."""
    first, live = r["first"][k], r["live"][k]
    if first is None:
        return "not this half"
    if first == live:
        return day(s, live)
    small = f"{r['offer'][k]}% from {day(s, first)}"
    return small if live is None else f"{small}, all from {day(s, live)}"


def leans_on(s: Scenario, order: list[str], hold: bool, base: dict) -> list[dict]:
    """What happens to the dates if one fix gives only half of what the plan counts on."""
    out = []
    names = {i.id: i.name for i in s.items}
    for i in s.items:
        if i.kind != "fix" or base["ready"][i.id] is None or counted(s, i) == 0:
            continue
        half = round(counted(s, i) * 50, 1)
        weaker = s.model_copy(update={"items": [
            o.model_copy(update={"tested_pct": half}) if o.id == i.id else o for o in s.items]})
        r = simulate(weaker, order, hold)
        moves = [{"name": names[k], "before": state(s, base, k), "after": state(s, r, k)}
                 for k in base["live"] if state(s, r, k) != state(s, base, k)]
        worse = score(r) > score(base)
        if worse:
            out.append({"id": i.id, "name": i.name, "half_pct": half, "moves": moves,
                        "late": round(r["late"]) - round(base["late"]), "net": round(r["net"] - base["net"]),
                        "legal_weeks": r["legal_weeks"] - base["legal_weeks"], "score": score(r)})
    out.sort(key=lambda x: x.pop("score"), reverse=True)
    return out


def pct_over(x: float, line: float) -> str:
    """A share just over the line must not be rounded down onto it."""
    digits = next((d for d in range(1, 6) if round(x * 100, d) > line * 100), 6)
    return f"{x * 100:.{digits}f}%"


def launch_row(s: Scenario, r: dict, i: Item, hold: bool) -> dict:
    promised, built, live = week_of(s, i.due), r["ready"][i.id], r["live"][i.id]
    teams = {t.id: t.name for t in s.teams}
    first = r["first"][i.id]
    small = first is not None and first != live
    over = [] if live is None else [
        (w, n) for w in range(live, WEEKS) for n, row in enumerate(r["load"])
        if row[w] > 1 + EPS and i.shares.get(s.steps[n].id, 0) > 0]
    who = teams.get(r["last_team"][i.id])
    if promised >= WEEKS:
        verdict, why = "Later", "Promised after the 26 weeks of this plan."
    elif built is None:
        verdict = "Not this half"
        why = "Not built and tested within the 26 weeks" + (f"; {who} finishes last." if who else ".")
    elif over:
        w, n = over[0]
        share = i.shares.get(s.steps[n].id, 0) / 100
        top = max(range(live, WEEKS), key=lambda x: r["load"][n][x])
        verdict = "Overload"
        why = (f"{s.steps[n].name} passes its limit in the week of {day(s, w)} and peaks at "
               f"{pct_over(r['load'][n][top], 1)} in the week of {day(s, top)}. "
               f"This launch brings {r['volumes'][i.id][top] * share / r['limit'][n][top] * 100:.1f} points of that.")
    elif r["why_not"].get(i.id):
        w, n, use, without_it = r["why_not"][i.id]
        start = max(built, promised)
        why = (f"A full start on {day(s, start)} would put {s.steps[n].name} at {pct_over(use, 1 - s.reserve_pct / 100)} of its limit "
               f"in the week of {day(s, w)}; the safe line is {100 - s.reserve_pct:g}%.")
        if without_it:
            why += " That week is over the safe line even without this launch."
        if live is None:
            verdict = "Not this half"
            why += " No later start in this plan fits either."
        else:
            verdict = "Hold"
            fixes = [(r["ready"][f.id], f.name) for f in s.items
                     if f.step == s.steps[n].id and f.kind != "launch" and f.gain and r["ready"][f.id] is not None
                     and start < r["ready"][f.id] <= live]
            why += (f" It fits from {day(s, live)}, after {max(fixes)[1]} is in use." if fixes
                    else f" It fits from {day(s, live)}.")
    elif live is not None and live > promised:
        verdict = "Late build"
        why = f"Built and tested by {day(s, live)}" + (f"; {who} finishes last." if who else ".")
    else:
        verdict = "Go"
        why = "Built in time, and every step it uses stays " + (
            f"at or under {100 - s.reserve_pct:g}% of its limit." if hold else "within its limit.")
    pct = r["offer"].get(i.id)
    if small and live is None:
        verdict = "Small start"
        why += f" It runs at {pct}% from {day(s, first)} instead."
    elif small:
        why += f" Until then it runs at {pct}% from {day(s, first)}."
    return {"id": i.id, "name": i.name, "volume": i.volume, "promised": day(s, promised) if promised < WEEKS else None,
            "promised_week": promised, "built": day(s, built), "live": day(s, live), "live_week": live,
            "first": day(s, first), "first_week": first, "weeks_late": max(0, (WEEKS if live is None else live) - promised),
            "verdict": verdict, "why": why, "state": state(s, r, i.id),
            "small_start": i.small_start, "small_running": small, "offer_pct": pct,
            "offer_date": day(s, max(built, promised)) if pct and built is not None else None}


def describe(s: Scenario, order: list[str], hold: bool, extras: bool = True) -> dict:
    r = simulate(s, order, hold)
    items = {i.id: i for i in s.items}
    over = [(w, n) for w in range(WEEKS) for n, row in enumerate(r["load"]) if row[w] > 1 + EPS]
    rows = [launch_row(s, r, items[k], hold) for k in order if items[k].kind == "launch"]
    teams = []
    for t in s.teams:
        asked = sum(i.effort.get(t.id, 0) for i in s.items)
        free = t.engineers * (1 - t.upkeep_pct / 100)
        teams.append({"id": t.id, "name": t.name, "free_per_week": round(free, 1), "asked": round(asked),
                      "weeks_of_work": round(asked / free, 1) if free > EPS else None})
    work = []
    for k in order:
        i, ready = items[k], r["ready"][k]
        due = week_of(s, i.due) if i.due else None
        work.append({"id": k, "ready": day(s, ready), "ready_week": ready,
                     "missed_weeks": max(0, (WEEKS if ready is None else ready) - due) if i.kind == "legal" else 0,
                     "due": day(s, due) if due is not None and due < WEEKS else None})
    out = {"order": order, "hold": hold, "launches": rows, "teams": teams, "work": work,
           "load": [[round(x, 4) for x in row] for row in r["load"]],
           "need": [[round(x) for x in row] for row in r["need"]],
           "limit": [[round(x) for x in row] for row in r["limit"]],
           "waiting": [round(x) for x in r["waiting"]], "late": round(r["late"]),
           "longest_wait_days": round(r["longest_wait"] * 7, 1), "margin": round(r["margin"]),
           "delay_cost": round(r["delay_cost"]), "late_cost": round(r["late_cost"]), "net": round(r["net"]),
           "legal_weeks": r["legal_weeks"],
           "on_time": sum(1 for x in rows if x["live_week"] is not None and x["live_week"] == x["promised_week"]),
           "first_over": None if not over else {
               "week": day(s, over[0][0]), "step": s.steps[over[0][1]].name,
               "load": round(r["load"][over[0][1]][over[0][0]], 4)}}
    if extras:
        gone = can_wait(s, order, hold, score(r))
        out["can_wait"] = [{"id": k, "name": items[k].name, "weeks": round(sum(items[k].effort.values()))} for k in gone]
        out["leans_on"] = leans_on(s, order, hold, r)
    return out


def plan(s: Scenario, order: list[str], hold: bool) -> dict:
    """The list as it stands today, with every launch going live once built, beside the plan asked for."""
    listed = [i.id for i in s.items]
    return {"weeks": [day(s, w) for w in range(WEEKS)],
            "today": describe(s, listed, hold=False, extras=False), "plan": describe(s, order, hold)}
