"""1,000 moves of one table in the middle of a hand, and the usual way beside them.

    python -m tablemove.trials      counts everything again and saves it
"""

import json
import random
from concurrent.futures import ProcessPoolExecutor
from datetime import UTC, datetime
from functools import partial
from pathlib import Path

from . import evening, proof, servers
from .engine import Illegal
from .log import DuplicateClick, Log, StaleOwner

SAVED = Path(__file__).parent / "data" / "trials.json"
TROUBLES = ("none", "wake", "dies", "mid_click", "resend")
WAYS = ("move", 30, 120)
MOVES = 200

SLOW_DELAY = (2.0, 5.0)  # seconds a click waits on the old server
QUICK_DELAY = 0.25
# Seconds a player thinks, on average, at a quick and at a slower table. Quicker than the evening's calm
# tables on purpose: long hands are what the usual way loses, so the trials do not get to have many.
THINK = (4.0, 8.0)
FOUND_DEAD_AFTER = 2.0  # seconds until a replacement starts for a server that died


def _script(seed):
    """The hand as it goes when nothing moves: its actions and the seconds each player thinks."""
    rng = random.Random(f"{seed}-players")
    think = rng.choice(THINK)
    log = Log()
    table = _deal(log, seed)
    turns = []
    while table.hand is not None:
        seat = table.hand.to_act
        action, amount = evening.choose(table.hand, rng)
        wait = rng.expovariate(1 / think) if rng.random() > 0.01 else rng.uniform(25, 55)
        turns.append((seat, action, amount, min(wait, 55) + evening.REACT))
        servers.act(log, table, seat, action, amount, 0.0)
    return turns, dict(table.stacks)


def hand_lengths(seeds=range(MOVES)):
    """Seconds each trial hand lasts on a healthy server, sorted."""
    return sorted(sum(turn[3] + QUICK_DELAY for turn in _script(seed)[0]) for seed in seeds)


def _deal(log, seed):
    table = servers.Table(1, log.open_table(1, "old"))
    table.button = random.Random(f"{seed}-button").randint(1, 9)
    servers.deal(log, table, 0.0, random.Random(f"{seed}-deck"), late_entry=True)
    return table


def one(trouble, way, seed):
    """One move. `way` is "move", or the seconds the usual way waits for the running hand."""
    turns, as_if_never_moved = _script(seed)
    rng = random.Random(f"{seed}-move")
    log = Log()
    table = _deal(log, seed)
    old = table
    # The move starts during one turn of the hand: while its player thinks, or while the click waits.
    k = rng.randrange(len(turns))
    delays = [rng.uniform(*SLOW_DELAY) for _ in turns]
    t, starts = 0.0, []
    for (_, _, _, think), delay in zip(turns, delays):
        starts.append(t)
        t += think + delay
    stamp_k = starts[k] + turns[k][3]
    if trouble in ("wake", "resend"):
        pressed = stamp_k + delays[k] * rng.random()
    elif trouble == "mid_click":
        pressed = stamp_k - evening.HANDOVER * rng.random()
    else:
        pressed = starts[k] + (turns[k][3] + delays[k]) * rng.random()

    clicks, waits = [], []
    late_refused = resent = 0
    ready = None  # when the table is usable on the new server
    moved = cancelled = False
    now = 0.0

    def move(at):
        nonlocal table, ready, moved
        moved = True
        owner_no = log.take(1, "new", at)
        records = len(list(log.records(1, since_seq=log.last_seq(1, "start") - 1)))
        ready = at + evening.HANDOVER + evening.PER_EVENT * records
        if trouble == "dies":
            # The server that took the table is gone before it built anything; another takes it.
            owner_no = log.take(1, "spare", ready + FOUND_DEAD_AFTER)
            ready += FOUND_DEAD_AFTER + evening.HANDOVER + evening.PER_EVENT * records
        table, _ = servers.rebuild(log, 1, owner_no)

    def old_server_writes_late(seat, action, amount, click_id):
        nonlocal late_refused
        try:
            servers.act(log, old, seat, action, amount, ready, click_id)
        except StaleOwner:
            late_refused += 1
        except (Illegal, DuplicateClick):
            pass

    for i, (seat, action, amount, think) in enumerate(turns):
        if table.hand is None or cancelled:
            break
        stamp = now + think
        click_id = f"c{i}"
        if way == "move" and not moved and pressed <= stamp:
            move(pressed)
        answered = stamp + (delays[i] if not moved else QUICK_DELAY)
        if way == "move":
            if not moved and pressed < answered:
                # The click was on its way through the old server when the table was taken from it.
                move(pressed)
                answered = ready + QUICK_DELAY
                if trouble == "wake":
                    old_server_writes_late(seat, action, amount, click_id)
            elif moved and stamp < ready:
                answered = ready + QUICK_DELAY  # held at the door and handed to the new owner
        elif not moved and answered > pressed + way:
            if stamp <= pressed + way:
                clicks.append((click_id, 1, stamp))
            cancelled = True
            break
        clicks.append((click_id, 1, stamp))
        servers.act(log, table, seat, action, amount, answered, click_id)
        waits.append(answered - stamp)
        now = answered
        if trouble == "resend" and i == k:
            # The answer never arrived, so the player's program sends the same click once more.
            resent += 1
            try:
                if table.hand is not None:
                    servers.act(log, table, seat, action, amount, now + 3, click_id)
            except (DuplicateClick, Illegal):
                pass
            waits.append(now + 3 - stamp)
    if trouble == "wake" and moved and way == "move":
        old_server_writes_late(old.hand.to_act, "fold", 0, f"late{seed}") if old.hand else None

    if way != "move":
        if cancelled:
            # The wait is over: the old process is ended by force and the hand's chips go back.
            deadline = pressed + way
            start = next(log.records(1, since_seq=log.last_seq(1, "start") - 1))
            move(deadline)
            log.append(1, table.owner_no, start["hand_no"], "cancel", ready, {"stacks": start["data"]["stacks"]})
            for click_id, _, stamp in clicks:
                if not log.has_click(click_id):
                    log.append(1, table.owner_no, start["hand_no"], "refused", ready,
                               {"reason": "the hand was cancelled"}, click_id=click_id)
                    waits.append(ready - stamp)
        elif not moved:
            move(max(now, pressed))

    result = proof.count(log.records(), clicks, moved_hands=[] if cancelled else [(1, 1)])
    ended = any(r["kind"] == "end" for r in log.records(1))
    stacks = None if cancelled else servers.rebuild(log, 1, log.owner(1)[0])[0].stacks
    return {
        "hands_lost": 0 if ended else 1,
        "chips_off": int(bool(result["chips_off"])),
        "clicks_wrong": result["clicks_lost"] + result["clicks_doubled"],
        "pause": max(waits, default=0.0),
        "late_refused": late_refused,
        "resent": resent,
        "changed": False if cancelled else stacks != as_if_never_moved,
        "faults": proof.faults(result),
    }


def summarise(trouble, seeds=range(MOVES)):
    row = {"moves": len(seeds)}
    for way in WAYS:
        runs = [one(trouble, way, seed) for seed in seeds]
        row[str(way)] = {
            "hands_lost": sum(r["hands_lost"] for r in runs),
            "chips_off": sum(r["chips_off"] for r in runs),
            "clicks_wrong": sum(r["clicks_wrong"] for r in runs),
            "longest_pause": round(max(r["pause"] for r in runs), 1),
            "late_refused": sum(r["late_refused"] for r in runs),
        }
    return row


def compare_choices():
    """The evening under each choice, to say which one leaves the fewest clicks waiting too long."""
    out = {}
    for choice in evening.CHOICES:
        _, result = evening.result(choice)
        out[choice] = {k: result[k] for k in ("slow_clicks", "held_clicks", "longest_held", "seconds_to_move")}
    return out


def saved():
    return json.loads(SAVED.read_text())


def main():
    with ProcessPoolExecutor(max_workers=2) as pool:
        rows = dict(zip(TROUBLES, pool.map(partial(summarise, seeds=range(MOVES)), TROUBLES)))
    choices = compare_choices()
    SAVED.write_text(json.dumps({
        "made_at": datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC"),
        "rows": rows,
        "choices": choices,
        "best": min(choices, key=lambda c: choices[c]["slow_clicks"]),
    }, indent=1) + "\n")
    print(SAVED.read_text())


if __name__ == "__main__":
    main()
