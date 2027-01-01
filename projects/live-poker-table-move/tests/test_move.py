"""The hard rule: a table moves in the middle of play and no hand, chip or click is lost."""

import copy
import os
import random
import signal
import subprocess
import sys
from functools import cache
from pathlib import Path

import pytest

from tablemove import evening, proof, servers
from tablemove.log import DuplicateClick, Log, StaleOwner
from tablemove.plan import NoRoom, plan

# Deals a hand to a file, takes it for the new server and dies there, before rebuilding anything.
DIES_MID_MOVE = """
import os, random, signal, sys
from tablemove import servers
from tablemove.log import Log
log = Log(sys.argv[1])
table = servers.Table(1, log.open_table(1, "A"))
servers.deal(log, table, 0.0, random.Random(3), late_entry=True)
for n in range(4):
    servers.act(log, table, table.hand.to_act, "call" if table.hand.legal()[0] else "check", 0, 1.0 + n, f"c{n}")
print(table.hand.pot, "".join(table.hand.deck), flush=True)
log.take(1, "B", 6.0)
os.kill(os.getpid(), signal.SIGKILL)
"""


def call_or_check(table):
    return "call" if table.hand.legal()[0] else "check"


def dealt(late_entry=True, seed=3):
    log = Log()
    table = servers.Table(1, log.open_table(1, "A"))
    servers.deal(log, table, 0.0, random.Random(seed), late_entry)
    return log, table


def test_new_server_killed_in_the_middle_of_a_move_and_started_again(tmp_path):
    path = str(tmp_path / "log.db")
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(sys.path)}
    died = subprocess.run([sys.executable, "-c", DIES_MID_MOVE, path], capture_output=True, text=True, env=env,
                          timeout=60, check=False)
    assert died.returncode == -signal.SIGKILL, died.stderr
    pot, deck = died.stdout.split()

    log = Log(path)
    table, _ = servers.rebuild(log, 1, log.take(1, "B", 8.0))
    assert (table.hand_no, table.hand.pot, "".join(table.hand.deck)) == (1, int(pot), deck)
    while table.hand is not None:
        servers.act(log, table, table.hand.to_act, call_or_check(table), 0, 9.0)
    result = proof.count(log.records(), [(f"c{n}", 1, 1.0) for n in range(4)], moved_hands=[(1, 1)])
    assert proof.faults(result) == []
    assert result["replayed"] == 1


def test_the_old_server_wakes_up_and_writes_into_a_hand_that_moved():
    log, old = dealt()
    new, _ = servers.rebuild(log, 1, log.take(1, "B", 1.0))
    with pytest.raises(StaleOwner):
        servers.act(log, old, old.hand.to_act, call_or_check(old), 0, 2.0, "late")
    assert old.hand.pot == 300, "a refused write changes nothing on the old server either"
    assert new.hand.to_act == old.hand.to_act


def test_a_click_sent_twice_counts_once_even_when_it_is_that_seats_turn_again():
    log, table = dealt()
    seat = table.hand.to_act
    servers.act(log, table, seat, "call", 0, 1.0, "c1")
    with pytest.raises(DuplicateClick):
        servers.act(log, table, seat, "call", 0, 2.0, "c1")
    assert sum(r["click_id"] == "c1" for r in log.records()) == 1


def test_the_last_five_hands_are_there_after_the_move():
    log, table = dealt()
    rng = random.Random(1)
    for n in range(7):
        if table.hand is None:
            servers.deal(log, table, n, rng, late_entry=True)
        while table.hand is not None:
            servers.act(log, table, table.hand.to_act, call_or_check(table), 0, n)
    before = servers.public_view(log, 1)
    log.take(1, "B", 10.0)
    after = servers.public_view(log, 1)
    assert [h["hand_no"] for h in after["last_hands"]] == [3, 4, 5, 6, 7]
    assert after["last_hands"] == before["last_hands"]
    assert (after["button"], after["stacks"]) == (before["button"], before["stacks"])


@cache
def run(choice):
    return evening.result(choice)


@pytest.mark.parametrize("choice", evening.CHOICES)
def test_every_choice_loses_no_hand_no_chip_and_no_click(choice):
    _, result = run(choice)
    assert result["faults"] == [] and result["hands_lost"] == 0
    assert result["after"]["replayed"] > 0 and result["after"]["replay_failed"] == 0
    assert result["wait_before"] > 2
    assert result["wait_after"] < 1
    assert all(share <= 0.75 for share in result["share_after"].values())


def test_a_click_during_a_move_is_answered_once():
    night, result = run("now")
    assert result["held_clicks"] > 0 and result["stale_refused"] > 0
    rows = {}
    for record in night.log.records():
        if record["click_id"]:
            rows[record["click_id"]] = rows.get(record["click_id"], 0) + 1
    assert all(rows[click] == 1 for click in night.held)


def test_a_moved_table_keeps_seats_button_and_deck():
    night, _ = run("now")
    tbl, hand_no = night.moved_hands[0]
    records = [r for r in night.log.records(tbl) if r["hand_no"] == hand_no]
    start = next(r for r in records if r["kind"] == "start")
    end = next(r for r in records if r["kind"] == "end")
    assert start["owner_no"] < end["owner_no"], "the hand began on one server and ended on another"
    assert "".join(end["data"]["deck"]) == "".join(night.log.deck(tbl, hand_no))


def test_no_room_moves_nothing_and_asks_for_a_server():
    tables = {t: ("ABCD"[t % 4], 0.25) for t in range(1, 161)}
    with pytest.raises(NoRoom, match="start one more server first"):
        plan(tables, {}, 0.175)


def _record(records, kind, n=5):
    return [r for r in records if r["kind"] == kind][n]


def chip_gone(records):
    stacks = _record(records, "end")["data"]["stacks"]
    seat = next(s for s in stacks if stacks[s] >= 100)
    stacks[seat] -= 100


def hand_number_twice(records):
    first = _record(records, "start")
    records.append(copy.deepcopy(first) | {"seq": records[-1]["seq"] + 1, "t": records[-1]["t"]})


def click_missing(records):
    records.remove(next(r for r in records if r["kind"] == "act" and r["click_id"]))


def entry_by_old_owner(records):
    moved = _record(records, "owner", 0)
    old = next(r for r in records if r["tbl"] == moved["tbl"] and r["kind"] == "act")
    records.append(old | {"click_id": None, "data": old["data"] | {"put": 0}, "t": records[-1]["t"]})


def another_deck(records):
    deck = _record(records, "end")["data"]["deck"]
    deck[-1], deck[-2] = deck[-2], deck[-1]


@pytest.mark.parametrize(
    "plant, check",
    [(chip_gone, "chips"), (hand_number_twice, "hand numbers"), (click_missing, "clicks"),
     (entry_by_old_owner, "old owner"), (another_deck, "deck")],
)
def test_the_count_finds_a_planted_fault(plant, check):
    night, _ = run("now")
    records = list(night.log.records())
    assert proof.faults(proof.count(records, night.door_list())) == []
    plant(records)
    assert check in proof.faults(proof.count(records, night.door_list()))


def test_the_count_shares_no_code_with_the_servers():
    source = Path(proof.__file__).read_text()
    assert "from ." not in source and "import tablemove" not in source


def test_a_running_hand_shows_no_card():
    log, table = dealt()
    view = str(servers.public_view(log, 1))
    assert not any(card in view for card in table.hand.deck)


def test_the_turn_clock_goes_by_the_stamp_and_not_by_when_a_busy_server_gets_to_it():
    log, table = dealt()
    # Stamped in time, written two minutes later by a server that was behind.
    seat = table.hand.to_act
    servers.act(log, table, seat, "call", 0, 120.0, "in-time", stamp=59.0)
    assert [r["data"]["seat"] for r in log.records() if r["kind"] == "act"] == [seat]
    # The next player's clock started when that action was written. This click is stamped too late,
    # also after the table has moved.
    table, _ = servers.rebuild(log, 1, log.take(1, "B", 121.0))
    seat = table.hand.to_act
    servers.act(log, table, seat, "call", 0, 200.0, "too-late", stamp=181.0)
    refused, done = list(log.records())[-2:]
    assert (refused["kind"], refused["click_id"]) == ("refused", "too-late")
    assert (done["data"]["action"], done["data"]["seat"], done["click_id"]) == ("fold", seat, None)
