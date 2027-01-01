"""Makes the made-up week of sign-in events and the three files that go with it.

The number of shops in each cell that get in is fixed, so the page's figures are chosen here
and counted again by the check. Fixed seed: running this twice writes the same bytes.
"""

import gzip
import json
import random
from datetime import UTC, datetime, timedelta
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "src" / "rolloutcheck" / "static" / "data"
DAYS = ["2026-12-23", "2026-12-24", "2026-12-28", "2026-12-29", "2026-12-30"]
FAULT_DAY = "2026-12-30"  # the text message sender fails for old and new alike
GROUPS = ["own", "shared", "forgetful", "old_computer", "terminal"]
# group: (new shops, of which get in), (old shops, of which get in). One shop in ten is new.
CELLS = {
    "own": ((300, 298), (2700, 2538)),
    "shared": ((62, 38), (558, 513)),
    "forgetful": ((60, 59), (540, 486)),
    "old_computer": ((52, 51), (468, 426)),
    "terminal": ((44, 43), (396, 360)),
}
rng = random.Random(20261231)
events = []
serial = 0


def stamp(moment):
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def attempt(shop, group, arm, moment, how):
    global serial
    serial += 1
    ident = f"a{serial:06d}"
    off = timedelta(hours=1) if rng.random() < 0.03 else timedelta()

    def event(name, seconds):
        at = moment + timedelta(seconds=seconds)
        device = at + off if name == "started" else at
        events.append({"name": name, "shop": shop, "group": group, "arm": arm, "attempt": ident,
                       "time": stamp(device), "received": stamp(at)})

    event("started", 0)
    if how == "never_reached_server":
        return
    if arm == "old":
        if how != "abandoned":
            event("signed_in", rng.randint(150, 400) if how == "slow" else rng.randint(9, 60))
        return
    event("challenge_sent", 1)
    if how == "abandoned":
        return
    if how == "fallback":
        event("fallback_password", rng.randint(15, 60))
        event("signed_in", rng.randint(65, 100))
        return
    took = rng.randint(150, 400) if how == "slow" else rng.randint(3, 30)
    event("assertion_ok", took)
    event("signed_in", took + 1)


def main():
    shops = [(g, arm, i < good) for g, cells in CELLS.items()
             for arm, (count, good) in zip(("new", "old"), cells, strict=True) for i in range(count)]
    rng.shuffle(shops)
    filed, gave_up, changed = {}, 0, None
    for number, (group, arm, gets_in) in enumerate(shops, 1):
        shop = f"s{number:04d}"
        filed[shop] = [group, arm]
        if changed is None and group == "shared" and arm == "new":
            changed = shop
        if gets_in:
            bad_days = {rng.choice(DAYS)} if rng.random() < 0.12 else set()
            if rng.random() < 0.25:
                bad_days.add(FAULT_DAY)
        else:
            bad_days = set(DAYS) - ({rng.choice(DAYS)} if rng.random() < 0.4 else set())
        quits = not gets_in and group == "shared" and arm == "new" and gave_up < 6
        gave_up += quits
        for day in DAYS:
            # Some shops skip a day. A shop that does not get in skips none, or its share would drift.
            if gets_in and not bad_days and rng.random() < 0.08:
                continue
            seen_group = "own" if shop == changed and day >= DAYS[3] else group
            moment = datetime.fromisoformat(f"{day}T07:00:00").replace(tzinfo=UTC)
            moment += timedelta(seconds=rng.randint(0, 3 * 3600))
            if day in bad_days:
                kinds = ["abandoned", "slow", "never_reached_server"] + (["fallback"] * 3 if arm == "new" else [])
                attempt(shop, seen_group, arm, moment, rng.choice(kinds))
                if quits and day == DAYS[1]:
                    break
                # They try again until they are in.
                attempt(shop, seen_group, arm, moment + timedelta(minutes=12), "ok")
            else:
                attempt(shop, seen_group, arm, moment, "ok")
        if number == 40:  # one shop that keeps trying
            for i in range(60):
                attempt(shop, group, arm, datetime(2026, 12, 29, 11, i, tzinfo=UTC), "abandoned")
            attempt(shop, group, arm, datetime(2026, 12, 29, 13, 0, tzinfo=UTC), "ok")

    twice = rng.sample(events, len(events) // 100)
    log = sorted(events + twice, key=lambda e: (e["received"], e["attempt"], e["name"]))
    DATA.mkdir(parents=True, exist_ok=True)
    body = "".join(json.dumps(e, separators=(",", ":")) + "\n" for e in log)
    (DATA / "week.jsonl.gz").write_bytes(gzip.compress(body.encode(), 9, mtime=0))

    write("filed.json", {"written": "2026-12-16", "groups": [{"id": g} for g in GROUPS], "shops": filed})
    write("record.json", record())
    write("choice.json", {"worst_fall_points": 10, "stand_in_days": 90, "look_again_days": 14})


def record():
    entries = []

    def release(date, took, by, what="released"):
        finished = (datetime.fromisoformat(date) - timedelta(days=took)).date().isoformat()
        entries.append({"date": date, "code_finished": finished, "what": what, "by": by})

    for date, took in zip(["2026-07-13", "2026-07-27", "2026-08-10", "2026-08-24", "2026-09-07", "2026-09-21"],
                          [10, 9, 8, 9, 11, 9], strict=True):
        release(date, took, "Priya")
    release("2026-08-10", 8, "Tomas", "put_back")
    for date, took in zip(["2026-10-12", "2026-10-26", "2026-11-09", "2026-11-23", "2026-12-07", "2026-12-22"],
                          [3, 4, 3, 2, 3, 3], strict=True):
        release(date, took, "Priya")
    entries.sort(key=lambda e: (e["date"], e["what"]))
    return {"today": "2026-12-31", "service": "sign-in", "owner": "Priya", "stand_in": "Tomas", "releases": entries}


def write(name, data):
    (DATA / name).write_text(json.dumps(data, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
