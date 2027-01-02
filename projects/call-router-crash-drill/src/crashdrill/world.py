"""Plays the callers and the interpreters, as one process. It talks to the routers through the store alone.

python -m crashdrill.world DB T0 SPEED END CALLS_JSON
"""

import heapq
import json
import os
import random
import sys
import time

from crashdrill.store import Store

DECLINES = 0.03


def main(argv=None, store_class=Store):
    path, t0, speed, end, calls_path = argv or sys.argv[1:]
    t0, speed, end = float(t0), float(speed), float(end)
    parent = os.getppid()
    with open(calls_path) as f:
        data = json.load(f)
    calls = {c["id"]: c for c in data["calls"]}

    def now():
        return (time.monotonic() - t0) * speed

    store = store_class(path, now)
    # (second of the rush, order, what, data)
    todo = [(c["arrive"], 0, "arrive", c["id"]) for c in calls.values()]
    todo += [(c["arrive"] + c["patience"], 2, "patience", c["id"]) for c in calls.values()]
    todo += [(p["off_at"], 1, "log_off", p["id"]) for p in data["interpreters"] if p["off_at"]]
    heapq.heapify(todo)
    rung, talking, late, reported, n = set(), set(), 0.0, 0.0, 0
    while time.monotonic() < t0:
        time.sleep(0.002)
    while now() < end and os.getppid() == parent:
        while todo and todo[0][0] <= now():
            planned, _, what, item = heapq.heappop(todo)
            late = max(late, (now() - planned) / speed)
            if what == "arrive":
                store.arrive(item, calls[item]["lang"], calls[item]["arrive"])
            elif what == "patience":
                store.hang_up(item)
            elif what == "log_off":
                store.log_off(item)
            elif what == "end_talk":
                store.end_talk(item)
            elif what == "answer":
                offer, attempt, yes = item
                (store.accept if yes else store.decline)(offer, attempt)
        for offer, caller, attempt, state in store.all(
                "SELECT o.id, o.caller, c.attempt, o.state FROM offer o JOIN caller c ON c.id=o.caller "
                "WHERE o.state IN ('ringing','talking')"):
            if state == "ringing" and (offer, attempt) not in rung:
                rung.add((offer, attempt))
                draw = random.Random(f"{caller}:{attempt}")
                n += 1
                heapq.heappush(todo, (now() + draw.uniform(1, 4), 3 + n, "answer",
                                      (offer, attempt, draw.random() >= DECLINES)))
            elif state == "talking" and offer not in talking:
                talking.add(offer)
                n += 1
                heapq.heappush(todo, (now() + calls[caller]["talk"], 3 + n, "end_talk", offer))
        if late > reported + 0.05:
            reported = late
            with store.write() as db:
                db.execute("INSERT INTO stat VALUES('world',?,?,0)", (now(), late))
        time.sleep(0.012)


if __name__ == "__main__":
    main()
