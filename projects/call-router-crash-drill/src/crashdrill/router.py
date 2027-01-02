"""One call router, run as its own process. It keeps no caller in memory between writes.

python -m crashdrill.router DB T0 SPEED END NAME [FAULT]
FAULT (used to build the crash count, never by the page) is kill:POINT:N or stop:POINT:N.
"""

import os
import signal
import sys
import time

from crashdrill.store import Store

POINTS = ("before_claim_written", "after_claim", "after_offer", "after_accept", "during_hang_up", "idle")


def main(argv=None, store_class=Store):
    path, t0, speed, end, name = (argv or sys.argv[1:])[:5]
    fault = (argv or sys.argv[1:])[5:]
    t0, speed, end = float(t0), float(speed), float(end)
    parent = os.getppid()
    seen = {}

    def hook(point):
        if not fault:
            return
        how, at, nth = fault[0].split(":")
        if point != at:
            return
        seen[point] = seen.get(point, 0) + 1
        if seen[point] == int(nth):
            os.kill(os.getpid(), signal.SIGKILL if how == "kill" else signal.SIGSTOP)

    def now():
        return (time.monotonic() - t0) * speed

    store = store_class(path, now, hook)
    while time.monotonic() < t0:
        time.sleep(0.002)
    busy, last_stat = 0.0, 0.0
    while now() < end and os.getppid() == parent:
        started = time.monotonic()
        worked = work(store, name, now, hook)
        spent = time.monotonic() - started
        busy += spent
        alive = time.monotonic() - t0
        if alive - last_stat >= 0.25:
            with store.write() as db:
                db.execute("INSERT INTO stat VALUES(?,?,?,?)", (name, now(), busy, alive))
            last_stat = alive
        if not worked:
            hook("idle")
            time.sleep(0.015)
        else:
            time.sleep(0.002)  # lets the other routers reach the queue too


def work(store, name, now, hook):
    worked = store.close_hang_ups(name) + store.expire(name)
    taken = store.take_over(name)
    mine = store.accepted(name)
    for claim in mine:
        if now() < claim.lease_end:  # a look at the clock; the number check inside the write is what counts
            hook("after_accept")
            store.connect(name, claim)
            worked += 1
    claim = store.claim(name)
    if claim:
        hook("after_claim")
        if now() < claim.lease_end:
            hook("after_look")
            if store.ring(name, claim):
                hook("after_offer")
        worked += 1
    return worked + (1 if taken else 0)


if __name__ == "__main__":
    main()
