"""One press: build both feeds around the chosen moment, check the backup, order the switch, count."""

import base64
import math
from functools import lru_cache

from . import checks, counter, forecast, mover, nmos, picture, sim

CHOICES = ("now", "break", "halftime")
BEFORE, TOTAL, BACKUP_HISTORY = 288, 480, 600  # frames
NEXT_SHOW = "2027-01-16"
ON_SCREEN_FRAMES = 96  # pictures sent to the page


def clock(t: float) -> str:
    minutes = int(t + sim.START) // 60
    return f"{(minutes // 60 - 1) % 12 + 1}:{minutes % 60:02d} PM"


def moment(evening: sim.Evening, when: str) -> float:
    ahead = sim.ASSUMPTIONS["evening"]["order_ahead_s"]
    return {"now": evening.now + ahead, "break": evening.next_break, "halftime": evening.half_time}[when]


@lru_cache(maxsize=1)
def known() -> dict:
    """What can be said at 8:12, before anything is pressed."""
    e = sim.Evening.prepared()
    readings = e.readings(e.now)
    f = forecast.forecast(readings, e.now)
    limit = e.room_ms(f.sign > 0)
    early = f.early_edge(limit - e.jitter_ms)
    return {
        "readings": readings,
        "forecast": f,
        "limit_ms": limit,
        "early": early,
        "late": f.late_edge(limit),
        "last_safe": 60 * math.floor(early / 60),
        "noticeable": next(t for t, v in readings if abs(v) > 0.5),
    }


def without_switch(evening: sim.Evening) -> float:
    """When viewers would first see it if nobody switched."""
    return evening.first_late(evening.loss, evening.loss + 3 * 3600)


def _thumb(pictures: list[bytes]) -> list[str]:
    return [base64.b64encode(picture.luma(p)).decode() for p in pictures]


def press(when: str, backup_lost: float | None = None) -> dict:
    e = sim.Evening.prepared()
    at = moment(e, when)
    at_ticks = round((e.tai_base + at) * sim.TICK_HZ)
    first = sim.first_frame_from(at) - BEFORE
    last = first + TOTAL - 1

    def backup_error(n: int) -> float:
        t = sim.frame_time(n)
        return e.error_ms(t) if backup_lost is not None and t >= backup_lost else 0.0

    main = [mover.receive(e, n, mover.send(e, n, e.error_ms(sim.frame_time(n))))
            for n in range(first, last + 1)]
    backup = [mover.receive(e, n, mover.send(e, n, backup_error(n)))
              for n in range(sim.first_frame_from(at) - BACKUP_HISTORY, last + 1)]

    # What was on the screen when the packets start: calculated, frame by frame.
    held = first - 1
    while e.is_lost(held):
        held -= 1
    on_screen = mover.receive(e, held, mover.send(e, held, e.error_ms(sim.frame_time(held))))
    lost_before = sum(e.is_lost(n) for n in range(sim.first_frame_from(e.loss), held))

    # The last 10 seconds: every picture that had left the source by the switch.
    recent = backup[:BACKUP_HISTORY]
    result = checks.check(
        backup_status="Unhealthy" if backup_lost is not None and backup_lost <= at else "Healthy",
        backup=[(f.code, f.data) for f in recent],
        main=[(f.code, f.data) for f in main],
        main_lost=e.loss,
        backup_lost=backup_lost,
        expected=BACKUP_HISTORY,
    )
    seen_from = without_switch(e)
    out = {
        "when": when,
        "moved_at": clock(at),
        "moved_at_s": at,
        "checks": result,
        "seen_from": clock(seen_from),
        "seen_from_s": seen_from,
        "switched": False,
        "order": None,
    }
    if warning := checks.warning(result):
        out["sentence"] = f"{warning} No switch was made."
        return out

    with nmos.Link() as link:
        order = link.order_switch(at_ticks)
        link.receiver.advance(at_ticks)
        active = link.read_active()
    ordered = nmos.ticks_of(active["activation"]["activation_time"])
    played = mover.join(e, on_screen, main, backup, ordered)
    tally = counter.count(played.pictures, first, last)
    tally["missing"] += lost_before
    tally["went_in"] += lost_before
    at_once = mover.join(e, on_screen, main, backup, ordered, walk=False)
    stamps = counter.count(mover.join(e, on_screen, main, backup, ordered, by="stamp").pictures, first, last)

    gap = played.longest_gap_ms()
    missing, twice = tally["missing"], tally["twice"]
    if not missing and not twice:
        sentence = (
            f"{tally['went_in']} frames went in, {tally['came_out']} came out. None missing, none shown "
            f"twice. Without the switch viewers would have seen it from {clock(seen_from)}."
        )
    elif held < first - 1:
        sentence = (
            f"Too late. From {clock(seen_from)} the picture broke up, then stood still. {missing:,} frames "
            f"were gone before the switch at {clock(at)}."
        )
    else:
        sentence = f"The switch was not clean: {missing:,} frames missing, {twice:,} shown twice."

    out |= tally
    out |= {
        "switched": True,
        "sentence": sentence,
        "longest_gap_ms": round(gap, 2),
        "gap_at_once_ms": round(at_once.longest_gap_ms(), 2),
        "by_stamps": {"missing": stamps["missing"], "twice": stamps["twice"]},
        "error_ms": round(e.error_ms(at), 1),
        "order": order | {"active": {k: active[k] for k in ("sender_id", "activation")}},
        "clip": _clip(played, on_screen, at, first),
        "report": _report(e, when, at, tally, held < first - 1, seen_from),
        "measured": e.readings(at)[5::6],
    }
    return out


def _clip(played: mover.Played, on_screen: mover.Frame, at: float, first: int) -> dict:
    """The pictures around the switch, each with its number, for the page to play."""
    numbers = [counter.read_number(p) for p in played.pictures]
    switch = next(i for i, n in enumerate(numbers) if sim.frame_time(n) >= at)
    start = max(0, switch - ON_SCREEN_FRAMES // 3)
    shown = played.pictures[start : start + ON_SCREEN_FRAMES]
    return {"width": picture.WIDTH, "height": picture.HEIGHT, "switch": switch - start,
            "numbers": numbers[start : start + ON_SCREEN_FRAMES], "frames": _thumb(shown),
            "held": numbers[0] < first - 1}


def _report(e: sim.Evening, when: str, at: float, tally: dict, late: bool, seen_from: float) -> list[str]:
    lost = tally["missing"]
    saw = (f"the picture broke up from {clock(seen_from)} and stood still until {clock(at)}" if late
           else "no break in the picture")
    decided = {"now": "switch at once", "break": "switch at the next break",
               "halftime": "switch at half time"}[when]
    return [
        f"Viewers saw: {saw}. Frames lost: {lost:,}.",
        "Cause: the main device lost the common clock and ran on its own; its time stamps fell behind.",
        f"Began: {clock(e.loss)}. Noticed: {clock(e.now)}. No alarm fired, though the receiver's readings "
        f"showed it from {clock(known()['noticeable'])}.",
        f"Decided: engineering lead on duty, at {clock(e.now)}: {decided} ({clock(at)}).",
        "Change: before every show, main and backup each report that they have the common clock, from two "
        "different clock devices; one switch to backup and back is rehearsed and its frames counted.",
        f"Owner: head of broadcast engineering. Date: before the show of {NEXT_SHOW}.",
        "Proof: the rehearsal count is in the show log, and a test loss of the clock raises an alarm within "
        "one minute.",
    ]


def first_picture() -> dict:
    """The main feed as it looks at 8:12."""
    e = sim.Evening.prepared()
    n = sim.first_frame_from(e.now)
    frame = mover.receive(e, n, mover.send(e, n, e.error_ms(e.now)))
    return {"width": picture.WIDTH, "height": picture.HEIGHT, "number": counter.read_number(frame.data),
            "frame": _thumb([frame.data])[0]}
