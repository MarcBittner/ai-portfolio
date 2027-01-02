"""The count: a made-up year with its own record of who really saw which password.

The generator keeps that record. The checker gets only the files the clinic would have, and is scored against the
record afterwards. The rules were written on RULE_SEED; the page shows SHOWN_SEED."""
import random
from dataclasses import dataclass
from datetime import datetime, timedelta
from functools import lru_cache

from . import knows
from .files import Files

RULE_SEED, SHOWN_SEED = 11, 2027
EVENTS, LOGINS = 90, 14
TEAMS = ["Urgent care", "Dementia care", "Care navigation", "Intake", "Billing", "Operations"]
YEAR, LOG_START = datetime(2026, 1, 1), datetime(2026, 2, 1)
LISTS_ON = [datetime(2026, 1, 1), datetime(2026, 4, 1), datetime(2026, 7, 1), datetime(2026, 10, 1)]  # one a quarter
END = datetime(2026, 12, 31)


@dataclass
class World:
    files: Files
    truth: dict  # (event number, login) -> the person saw the password valid then
    events: list  # (person, day, team before, team after or None)


def _some_day(rng, start, end):
    return start + timedelta(days=rng.randrange(max(1, (end - start).days)), hours=rng.randrange(8, 18))


def make_world(seed: int) -> World:
    rng = random.Random(seed)
    logins = []
    for n in range(LOGINS):
        created = _some_day(rng, datetime(2025, 3, 1), datetime(2026, 2, 15))
        saved = sorted(_some_day(rng, max(created, YEAR), END) for _ in range(rng.choice([0, 0, 1, 1, 2])))
        rotates = n in (3, 9)
        # changes made on the vendor's own site and never saved in the vault
        vendor = []
        if rotates:
            vendor = [_some_day(rng, datetime(2026, 5, 1), END)]
        elif rng.random() < 0.12:
            vendor = [_some_day(rng, YEAR, END)]
        logins.append({"id": f"S{n}", "team": TEAMS[n % len(TEAMS)], "created": created, "saved": saved,
                       "vendor": vendor, "rotates": rotates, "edits": [_some_day(rng, LOG_START, END)]})

    people, events = {}, []
    while len(events) < EVENTS:
        pid = f"g{len(people)}"
        start = _some_day(rng, datetime(2025, 1, 1), datetime(2026, 5, 1))
        team = rng.choice(TEAMS)
        spans = [[team, start, None]]
        day = max(start, YEAR)
        for _ in range(rng.choice([0, 1, 1, 1, 2])):
            day = _some_day(rng, day + timedelta(days=30), day + timedelta(days=170))
            if day >= END:
                break
            new = rng.choice([t for t in TEAMS if t != spans[-1][0]])
            spans[-1][2] = day
            spans.append([new, day, None])
            events.append((pid, day, spans[-2][0], new))
        if rng.random() < 0.55:
            last = _some_day(rng, spans[-1][1] + timedelta(days=20), spans[-1][1] + timedelta(days=200))
            if last < END:
                spans[-1][2] = last
                events.append((pid, last, spans[-1][0], None))
        # most people look up a login now and then; a few never open the shared ones
        people[pid] = {"spans": spans, "diligence": rng.choice([0.0, 0.4, 0.8, 0.95]),
                       "roster_has_move": rng.random() < 0.8}
    events = events[:EVENTS]

    log, reads = [], {}
    for pid, p in people.items():
        for team, start, end in p["spans"]:
            for login in (x for x in logins if x["team"] == team):
                if rng.random() >= p["diligence"]:
                    continue
                for _ in range(rng.choice([1, 2, 3])):
                    when = _some_day(rng, max(start, login["created"]), end or END)
                    if when < (end or END) and when >= login["created"]:
                        reads.setdefault((pid, login["id"]), []).append(when)
                        if when >= LOG_START:
                            log.append({"date": when.isoformat(), "type": rng.choice([1108, 1111, 1114]),
                                        "memberId": pid, "itemId": login["id"]})
    for login in logins:
        for when in login["edits"] + [d for d in login["saved"] if d >= LOG_START]:
            log.append({"date": when.isoformat(), "type": 1101, "memberId": "admin", "itemId": login["id"]})

    # a colleague tells somebody from another team the password while they cover a shift: no file shows that
    for pid, p in people.items():
        if rng.random() < 0.12:
            team, start, end = p["spans"][0]
            other = rng.choice([x for x in logins if x["team"] != team])
            when = _some_day(rng, max(start, other["created"], YEAR), END)
            if when < (end or END):
                reads.setdefault((pid, other["id"]), []).append(when)

    truth = {}
    for number, (pid, day, _, new) in enumerate(events):
        for login in logins:
            if login["created"] > day or login["team"] == new:
                continue
            real = max([d for d in login["saved"] + login["vendor"] if d <= day], default=login["created"])
            truth[(number, login["id"])] = any(real <= r <= day for r in reads.get((pid, login["id"]), []))

    rotation = {"name": "Vendor asks for a new password every (days)", "value": "90"}
    items = [{"id": x["id"], "name": f"login {x['id']}", "collection": x["team"],
              "creationDate": x["created"].isoformat(), "login": {"username": x["id"]},
              "fields": [rotation] if x["rotates"] else [],
              "passwordHistory": [{"lastUsedDate": d.isoformat()} for d in x["saved"]]} for x in logins]
    files = Files(roster={}, events=sorted(log, key=lambda e: e["date"]), items=items, reviews=[],
                  log_start=LOG_START)
    world = World(files=files, truth=truth, events=events)
    world.people = people
    return world


def files_on(world: World, pid: str, day: datetime) -> Files:
    """The files as they stood on the day of the departure or move: nothing later is in them."""
    p = world.people[pid]
    spans = [s for s in p["spans"] if s[1] <= day]
    current = spans[-1]
    moved = current[1] if len(spans) > 1 and p["roster_has_move"] else None
    roster = {pid: {"id": pid, "name": pid, "team": current[0], "start_date": spans[0][1].date().isoformat(),
                    "team_changed": moved.isoformat() if moved else "", "last_day": ""}}
    reviews = []
    for when in LISTS_ON:
        if when > day:
            continue
        team = next((t for t, a, b in p["spans"] if a <= when and (b is None or when < b)), None)
        if team:
            reviews.append({"reviewed": when.isoformat(), "teams": {team: [pid]}})
    items = []
    for item in world.files.items:
        history = [h for h in item["passwordHistory"] if h["lastUsedDate"] <= day.isoformat()]
        items.append({**item, "passwordHistory": history})
    return Files(roster=roster, events=[e for e in world.files.events if e["memberId"] == pid], items=items,
                 reviews=reviews, log_start=world.files.log_start)


def evaluate(world: World) -> dict:
    score = {name: {"found": 0, "missed": 0, "false_open": 0, "cannot": 0, "cannot_known": 0}
             for name in ("usual", "history")}
    cases = []
    for number, (pid, day, before, new) in enumerate(world.events):
        files = files_on(world, pid, day)
        for item in files.items:
            known = world.truth.get((number, item["id"]))
            if known is None:
                continue
            # the usual check, set up properly: everything the person can open just before this departure or move
            usual = "open" if item["collection"] == before else "no"
            state = knows.verdict(files, pid, item["id"], day).state
            history = {"read": "open", "could": "open", "cannot": "cannot", "no": "no"}[state]
            for name, said in (("usual", usual), ("history", history)):
                s = score[name]
                if said == "cannot":
                    s["cannot"] += 1
                    s["cannot_known"] += known
                elif known:
                    s["found" if said == "open" else "missed"] += 1
                elif said == "open":
                    s["false_open"] += 1
            if known or usual != "no" or history != "no":
                cases.append({"case": number + 1, "event": "left" if new is None else "moved",
                              "day": day.date().isoformat(), "login": item["id"], "team": item["collection"],
                              "known": known, "usual": usual, "history": history})
    known = sum(world.truth.values())
    return {"events": len(world.events), "logins": len(world.files.items), "pairs": len(world.truth),
            "still_known": known, "usual": score["usual"], "history": score["history"], "cases": cases,
            "line": f"In {len(world.events)} departures and moves: the list of today finds {score['usual']['found']} "
                    f"of {known} passwords still known. With the history: {score['history']['found']}. "
                    f"Not decidable: {score['history']['cannot']}."}


@lru_cache(maxsize=1)
def run() -> dict:
    return evaluate(make_world(SHOWN_SEED))
