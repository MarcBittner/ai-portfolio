"""An invented health plan from a fixed seed: 160 families, their claims since January and four weeks of live traffic."""
import random
from functools import lru_cache

from .run import DAY, DAYS, Plan, World
from .stores import PERSON, YEAR, Event

DRAFT = Plan(dual=5, copy=3, source="claims", rate=120, dies=False, first=8, share=10, all=10, stop=13, back=None, key="number")
FILE_AT = 4 * 60  # the pharmacy file comes on Wednesdays at 04:00
RESENT_LIVE = 17


@lru_cache(1)
def world() -> World:
    r = random.Random(280)
    members = [f"F{f:03d}-{who}" for f in range(1, 161) for who in range(1, r.choice([1, 1, 2, 2, 3, 4, 5]) + 1)]
    heavy = {m: r.choice([.3, .6, 1, 1, 1.6, 3.5]) for m in members}
    paid = {m: [0, 0] for m in members}  # what the claims engine believes, to decide what the member still pays
    events: list[Event] = []
    correctable: list[Event] = []
    number = 0
    held: list[tuple[str, int, int]] = []

    def claim(t: int, m: str, kind: str, allowed: int, year: int = YEAR) -> Event:
        nonlocal number
        number += 1
        ded = min(allowed, max(0, PERSON[0] - paid[m][0]))
        oop = min(ded + (allowed - ded) // 5, max(0, PERSON[1] - paid[m][1]))
        e = Event(t, kind, f"{'RX' if kind == 'pharmacy' else 'CL'}{700000 + number * 7}", 1, m, year, ded, oop, 0, 0)
        if year == YEAR:
            # the engine learns of a pharmacy claim only with the next file, so two claims can both use the last of a deductible
            if kind == "pharmacy":
                held.append((m, ded, oop))
            else:
                paid[m][0] += ded
                paid[m][1] += oop
            correctable.append(e)
        return e

    weights = [heavy[m] for m in members]
    for day in range(-303, DAYS + 1):  # day 1 is 2 November
        start = (day - 1) * DAY
        weekday = (day - 1) % 7
        if weekday == 2:
            for m, d, o in held:
                paid[m][0] += d
                paid[m][1] += o
            held.clear()
            last_file = [claim(start + FILE_AT + i % 5, m, "pharmacy", r.randint(8, 240) * 100)
                         for i, m in enumerate(r.choices(members, weights, k=34))]
            events += last_file
            if day == RESENT_LIVE:  # the pharmacy partner sends the file a second time
                events += [e._replace(t=start + FILE_AT + 90 + i % 5) for i, e in enumerate(last_file)]
        if weekday < 5:
            for m in r.choices(members, weights, k=r.randint(11, 19)):
                events.append(claim(start + r.randint(7 * 60, 21 * 60), m, "claim", int(r.choice([r.uniform(30, 160), r.uniform(100, 800)]) * 100)))
            for _ in range(r.choice([0, 1, 1, 2, 3])):
                e = correctable.pop(r.randrange(max(0, len(correctable) - 260), len(correctable)))
                if e.t > start or not e.ded + e.oop:
                    continue
                share = r.choice([0, 0, r.uniform(.3, .9)])
                new = e._replace(t=start + r.randint(9 * 60, 18 * 60), kind="claim", version=2, ded=int(e.ded * share), oop=int(e.oop * share),
                                 was_ded=e.ded, was_oop=e.oop)
                events.append(new)
                if e.kind == "claim":
                    paid[e.member][0] += new.ded - e.ded
                    paid[e.member][1] += new.oop - e.oop
            if r.random() < .06:
                events.append(claim(start + r.randint(9 * 60, 18 * 60), r.choice(members), "claim", r.randint(60, 500) * 100, YEAR - 1))
        if day >= 1:
            for _ in range(r.randint(100, 130) if weekday < 5 else r.randint(25, 40)):
                m = r.choices(members, weights)[0]
                events.append(Event(start + r.randint(7 * 60, 21 * 60), "lookup", "", 0, m, 0, 0, 0, 0, 0))
    events.sort(key=lambda e: (e.t, e.claim, e.version))
    return World([e for e in events if e.t < 0], [e for e in events if e.t >= 0])
