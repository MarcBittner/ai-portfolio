"""Rules for a support week. All times are 15-minute slots from midnight."""

from datetime import date

PEOPLE = ["Ana", "Ben", "Chidi", "Dana", "Eli", "Farah", "Gus", "Hana", "Ivan", "June"]
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri"]
STARTS = [7, 7, 8, 8, 9, 9, 10, 10, 11, 11]
# hour of day -> people needed on phones
DEMAND = {7: 1, 8: 2, 9: 3, 10: 4, 11: 4, 12: 3, 13: 4, 14: 4, 15: 3, 16: 3, 17: 2, 18: 1}
SHIFT_SLOTS = 34
# offsets inside a shift that are not queue time
LUNCH = range(17, 19)
BREAKS = (8, 27)
HOLIDAYS = [
    (date(2027, 1, 1), "New Year's Day"),
    (date(2027, 1, 18), "Martin Luther King Jr. Day"),
    (date(2027, 5, 31), "Memorial Day"),
    (date(2027, 6, 18), "Juneteenth"),
    (date(2027, 7, 5), "Independence Day"),
    (date(2027, 9, 6), "Labor Day"),
    (date(2027, 11, 25), "Thanksgiving"),
    (date(2027, 11, 26), "Day after Thanksgiving"),
    (date(2027, 12, 24), "Christmas Eve"),
    (date(2027, 12, 31), "New Year's Eve"),
]
PER_HOLIDAY = 3
CHUNKS = (range(0, 4), range(4, 8), range(9, 13), range(13, 17), range(19, 23), range(23, 27), range(28, 32), range(30, 34))


def clock(slot: int) -> str:
    return f"{slot // 4:02d}:{slot % 4 * 15:02d}"


def day_plan(starts: list[int], min_phone_week: float) -> list[dict]:
    """Lay out one day. Phone blocks go where the floor is shortest; breaks and lunch are fixed by start time."""
    need = {h * 4 + q: n for h, n in DEMAND.items() for q in range(4)}
    have: dict[int, int] = {}
    per_day = -int(-min_phone_week * 4 // len(DAYS))  # slots of phone each day, rounded up
    plan = []
    for name, start in zip(PEOPLE, starts, strict=True):
        base = start * 4
        slots = {base + i: "other" for i in range(SHIFT_SLOTS)}
        for i in LUNCH:
            slots[base + i] = "lunch"
        for i in BREAKS:
            slots[base + i] = "break"
        plan.append({"name": name, "start": base, "slots": slots})

    def value(slot):
        short = need.get(slot, 0) - have.get(slot, 0)
        return 10 + short if short > 0 else short

    # one block per person per round, so early picks do not take every busy hour
    left = [per_day] * len(plan)
    while any(left):
        for i, p in enumerate(plan):
            chunks = [[p["start"] + k for k in c if p["slots"][p["start"] + k] == "other"] for c in CHUNKS]
            chunks = [c[: left[i]] for c in chunks if c and left[i]]
            if not chunks:
                left[i] = 0
                continue
            best = max(chunks, key=lambda c: sum(map(value, c)) / len(c))
            for s in best:
                p["slots"][s] = "phone"
                have[s] = have.get(s, 0) + 1
            left[i] -= len(best)
    for i, p in enumerate(plan):
        second = "chat" if i % 2 == 0 else "email"
        for s, v in p["slots"].items():
            if v == "other":
                p["slots"][s] = second
    return plan


def week(min_phone_week: float = 25) -> dict[str, list[dict]]:
    # start times rotate by one person each day so the late shift is shared
    return {d: day_plan(STARTS[i * 2 :] + STARTS[: i * 2], min_phone_week) for i, d in enumerate(DAYS)}


def gaps(plan: list[dict]) -> list[dict]:
    out: list[dict] = []
    for hour, n in DEMAND.items():
        for s in range(hour * 4, hour * 4 + 4):
            on = sum(p["slots"].get(s) == "phone" for p in plan)
            if on >= n:
                continue
            last = out[-1] if out else None
            if last and last["to_slot"] == s and last["short"] == n - on:
                last["to_slot"] = s + 1
            else:
                out.append({"from_slot": s, "to_slot": s + 1, "short": n - on})
    return [{**g, "from": clock(g["from_slot"]), "to": clock(g["to_slot"])} for g in out]


def blocks(person: dict) -> list[dict]:
    out: list[dict] = []
    for s, kind in sorted(person["slots"].items()):
        if out and out[-1]["kind"] == kind and out[-1]["end"] == s:
            out[-1]["end"] = s + 1
        else:
            out.append({"kind": kind, "start": s, "end": s + 1})
    return [{"kind": b["kind"], "from": clock(b["start"]), "to": clock(b["end"]), "start": b["start"], "end": b["end"]} for b in out]


def phone_hours(plans: dict[str, list[dict]]) -> dict[str, float]:
    return {n: sum(list(p["slots"].values()).count("phone") for d in plans.values() for p in d if p["name"] == n) / 4 for n in PEOPLE}


def change_start(day: str, name: str, new_start: int, min_phone_week: float = 25) -> dict:
    """A coordinator asks to start at another hour. Approve only if no half hour gets worse on phones."""
    plans = week(min_phone_week)
    before = plans[day]
    starts = [p["start"] // 4 for p in before]
    starts[PEOPLE.index(name)] = new_start
    after = day_plan(starts, min_phone_week)

    def short(plan):
        return {s: g["short"] for g in gaps(plan) for s in range(g["from_slot"], g["to_slot"])}

    old, new = short(before), short(after)
    worse = sorted(s for s, n in new.items() if n > old.get(s, 0))
    return {
        "approved": not worse,
        "worse": [clock(s) for s in worse],
        "plan": after,
        "gaps": gaps(after),
    }


def surge(day: str, from_hour: int, to_hour: int, extra: int, min_phone_week: float = 25) -> dict:
    """Short-notice phone cover: pull people off chat or email, least phone time first."""
    plan = week(min_phone_week)[day]
    window = range(from_hour * 4, to_hour * 4)
    load = {p["name"]: list(p["slots"].values()).count("phone") for p in plan}
    pool = [p for p in plan if any(p["slots"].get(s) in ("chat", "email") for s in window)]
    pool.sort(key=lambda p: (-sum(p["slots"].get(s) in ("chat", "email") for s in window), load[p["name"]]))
    added = dict.fromkeys(window, 0)
    moved = []
    for p in pool:
        take = [s for s in window if p["slots"].get(s) in ("chat", "email") and added[s] < extra]
        if not take:
            continue
        queues = sorted({p["slots"][s] for s in take})
        for s in take:
            p["slots"][s] = "phone"
            added[s] += 1
        times = [f"{b['from']}-{b['to']}" for b in blocks({"slots": dict.fromkeys(take, "phone")})]
        moved.append({"name": p["name"], "times": times, "from_queue": queues})
    short = [clock(s) for s in window if added[s] < extra]
    note = "\n".join(
        f"{m['name']}: please move from {' and '.join(m['from_queue'])} to phones on {day} {', '.join(m['times'])}. Your breaks and end time do not change."
        for m in moved
    )
    return {"moved": moved, "short_slots": short, "note": note, "plan": plan}


def holiday_rota(away: dict[str, list[str]] | None = None) -> dict:
    """Fewest holidays first; anyone who worked the previous one goes last."""
    away = away or {}
    count = dict.fromkeys(PEOPLE, 0)
    last: set[str] = set()
    rows = []
    for i, (day, label) in enumerate(HOLIDAYS):
        out = set(away.get(day.isoformat(), []))
        order = sorted(
            (n for n in PEOPLE if n not in out),
            key=lambda n: (n in last, count[n], (PEOPLE.index(n) - i * PER_HOLIDAY) % len(PEOPLE)),
        )
        picked = order[:PER_HOLIDAY]
        for n in picked:
            count[n] += 1
        rows.append(
            {
                "date": day.isoformat(),
                "holiday": label,
                "on": picked,
                "away": sorted(out),
                "back_to_back": sorted(last & set(picked)),
                "short": PER_HOLIDAY - len(picked),
            }
        )
        last = set(picked)
    return {"rows": rows, "count": count}
