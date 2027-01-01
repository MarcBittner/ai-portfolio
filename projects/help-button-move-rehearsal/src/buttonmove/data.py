"""The one source of made-up data, from a fixed seed: the recorded day and the 60 written cases.

`python -m buttonmove.data` writes cases.json. The day is rebuilt in memory on every start.
"""
import json
import random
from functools import lru_cache
from pathlib import Path

from .clock import DAY, HOUR, at

SEED = 20270104
REPORT, HELP, FALL, LOW_BATTERY, SILENT = "602", "101", "100", "302", "102"
STORY = "0417"
CASES = Path(__file__).with_name("cases.json")


def event(t, acct, code, seq, way="ip", zone="001", damaged=False):
    return {"t": t, "acct": acct, "code": code, "seq": seq, "way": way, "zone": zone, "damaged": damaged}


def number(events: list[dict], starts: dict[str, int]) -> list[dict]:
    """Give each account's messages rising numbers; 9999 is followed by 0001. A message that
    already has a number (a repeat) keeps it."""
    events.sort(key=lambda e: (e["t"], e["acct"]))
    last = dict(starts)
    for e in events:
        if e["seq"] is None:
            last[e["acct"]] = last.get(e["acct"], 0) % 9999 + 1
            e["seq"] = last[e["acct"]]
    return events


@lru_cache(maxsize=1)
def recorded_day() -> dict:
    rng = random.Random(SEED)
    move, end = at(2027, 1, 2, 18), at(2027, 1, 4)
    buttons, events = [], []
    accounts = [f"{201 + i:04d}" for i in range(600)]
    others = [a for a in accounts if a != STORY]
    stops = set(rng.sample(others, 5))
    for acct in accounts:
        # A button reports a little under every 24 hours.
        every = rng.randint(23 * HOUR + 20 * 60, 23 * HOUR + 50 * 60)
        if acct == STORY:
            last = at(2027, 1, 2, 7, 40)
        elif acct in stops:
            # Reports once on Saturday evening and then no more.
            first = rng.randint(move + 10 * 60, move + 5 * HOUR)
            last = first - every
            events.append(event(first, acct, REPORT, None))
        else:
            last = move - rng.randint(60, every - 60)
            t = last + every
            while t < end:
                events.append(event(t, acct, REPORT, None))
                t += every
            # A report in the ten minutes before the move arrives at both systems.
            if last >= move - 10 * 60:
                events.append(event(last, acct, REPORT, None))
                last -= every
        buttons.append({"account": acct, "last_report": last})
    reporting = [a for a in others if a not in stops]
    people = rng.sample(reporting, 45)
    for code, zone, count in ((HELP, "001", 25), (FALL, "002", 6), (LOW_BATTERY, "001", 8)):
        for _ in range(count):
            events.append(event(rng.randrange(move, end), people.pop(), code, None, zone=zone))
    starts = {a: rng.randint(1, 9000) for a in accounts}
    twice_at = at(2027, 1, 3, 9, 12, 10)
    events.append(event(twice_at, people[0], HELP, None))
    events.append(event(twice_at + 38, people[0], HELP, None))
    number(events, starts)
    # One press that got no answer: sent three times, the third over the mobile way.
    first = next(e for e in events if e["code"] == HELP and e["t"] > move + 2 * HOUR)
    events += [dict(first, t=first["t"] + 20), dict(first, t=first["t"] + 45, way="mobile")]
    # One message arrives damaged and is sent again.
    damaged = next(e for e in events if e["code"] == REPORT and e["t"] > move + 7 * HOUR)
    events.append(dict(damaged, damaged=True, t=damaged["t"] - 8))
    events.sort(key=lambda e: (e["t"], e["acct"], e["seq"]))
    # A help press at 5:57 PM that is still being handled when the move comes.
    open_alarm = {"account": people[1], "code": HELP, "seq": starts[people[1]],
                  "opened": move - 180, "closed": move + 540}
    return {"start": move, "end": end, "buttons": buttons, "events": events, "open": [open_alarm]}


KINDS = ("silent_before_move", "silent_after_move", "low_battery", "leading_zero", "merged_presses",
         "open_at_move", "number_wraps", "between_copy_and_move", "clock_change")
HARMLESS = ("order", "other_words", "seconds", "sent_again")


def written_case(kind: str, variant: int, rng: random.Random) -> dict:
    """A small day of twelve buttons with one planted loss or delay, or a harmless difference."""
    change = kind == "clock_change"
    move = at(2026, 10, 31, 18) if change else at(2027, 1, 2, 18)
    end = at(2026, 11, 2) if change else at(2027, 1, 4)
    accounts = [f"{n:04d}" for n in rng.sample(range(1001, 9000), 11)]
    planted = "0427" if kind == "leading_zero" else f"{rng.randint(100, 999):04d}"
    buttons, events, opened = [], [], []
    for acct in accounts:
        every = rng.randint(23 * HOUR + 20 * 60, 23 * HOUR + 50 * 60)
        last = move - rng.randint(HOUR, every - HOUR)
        buttons.append({"account": acct, "last_report": last})
        events += [event(t, acct, REPORT, None) for t in range(last + every, end, every)]
    starts = {a: rng.randint(1, 500) for a in accounts + [planted]}
    new = {"mode": 3}
    expect = []

    def plant(last, then=()):
        buttons.append({"account": planted, "last_report": last})
        events.extend(then)

    def steady():
        plant(move - 5 * HOUR, [event(move - 5 * HOUR + k * (23 * HOUR + 30 * 60), planted, REPORT, None)
                                for k in (1,)])

    def lost(code=SILENT, what="lost"):
        expect.append({"account": planted, "code": code, "what": what})

    evening = move + rng.randint(HOUR, 3 * HOUR)
    if kind == "silent_before_move":
        plant(move - rng.randint(6, 16) * HOUR)
        new = {"mode": 1}
        lost()
    elif kind == "silent_after_move":
        plant(move - 20 * HOUR, [event(move + HOUR, planted, REPORT, None)])
        new["restart_at"] = move + rng.randint(4, 12) * HOUR
        lost()
    elif kind == "low_battery":
        plant(move - 14 * HOUR, [event(move + HOUR * (variant + 1), planted, LOW_BATTERY, None)])
        new["any_signal_counts"] = True
        lost(what="late")
    elif kind == "leading_zero":
        steady()
        events.append(event(evening, planted, HELP, None))
        new["zero_dropped"] = planted
        lost(HELP)
    elif kind == "merged_presses":
        steady()
        events += [event(evening, planted, HELP, None), event(evening + 30 + variant * 10, planted, HELP, None)]
        new["merge_within"] = 120
        lost(HELP)
    elif kind == "open_at_move":
        steady()
        opened.append({"account": planted, "code": HELP, "seq": starts[planted],
                       "opened": move - 30 * (variant + 1), "closed": move + 600})
        new["open_handed_over"] = True
        lost(HELP)
    elif kind == "number_wraps":
        steady()
        starts[planted] = 9998
        events += [event(move + HOUR, planted, LOW_BATTERY, None), event(evening + HOUR, planted, HELP, None)]
        new["numbers_only_rise"] = True
        lost(HELP)
    elif kind == "between_copy_and_move":
        # A button fitted that day: its first report comes after the list is copied.
        first = move - 60 * (8 - variant)
        plant(None, [event(first, planted, REPORT, None)])
        new["no_replay"] = True
        lost()
    elif change:
        plant(move - 30 * HOUR, [event(evening, planted, REPORT, None)])
        new["wall_clock_day"] = True
        lost(what="late")
    else:
        steady()
        events += [event(evening, planted, HELP, None), event(evening + 2 * HOUR, accounts[0], FALL, None,
                                                              zone="002")]
        if kind == "order":
            events.append(event(evening + 2, accounts[1], HELP, None))
            new["delay"] = {planted: 3 + variant}
        elif kind == "other_words":
            new["other_words"] = True
        elif kind == "seconds":
            new["sweep"] = 10 + variant * 8
            plant_silent = f"{rng.randint(9001, 9999):04d}"
            buttons.append({"account": plant_silent, "last_report": move - (3 + variant) * HOUR + 7})
    number(events, starts)
    if kind == "sent_again":
        press = next(e for e in events if e["code"] == HELP)
        events.append(dict(press, t=press["t"] + 15 + variant, way="mobile"))
        events.sort(key=lambda e: (e["t"], e["acct"], e["seq"]))
    return {"kind": kind, "start": move, "end": end, "buttons": buttons, "events": events,
            "open": opened, "new": new, "expect": expect}


def written_cases() -> list[dict]:
    rng = random.Random(SEED + 1)
    planted = [written_case(kind, v, rng) for kind in KINDS for v in range(4)]
    harmless = [written_case(kind, v, rng) for kind in HARMLESS for v in range(6)]
    cases = planted + harmless
    for i, case in enumerate(cases):
        # Every second case is kept back from building and used for the figures on the page.
        case["id"], case["half"] = i + 1, "kept" if i % 2 else "build"
    return cases


if __name__ == "__main__":
    CASES.write_text(json.dumps(written_cases(), separators=(",", ":")) + "\n")
    print(f"{CASES.name}: {CASES.stat().st_size} bytes")
