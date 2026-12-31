import random

import psycopg

from arrive import store
from arrive.truck import Truck


def shift(receiver, truck, before, outage, run="r"):
    """Send for `before` ticks, cut the link for `outage` ticks, then run until the truck has nothing left."""
    def tick(link_up):
        truck.take()
        if link_up:
            truck.confirm(receiver.receive(run, truck.number, truck.batch()) or [])

    for _ in range(before):
        tick(True)
    for _ in range(outage):
        tick(False)
    for _ in range(2000):
        tick(True)
        if not truck.unconfirmed:
            return
    raise AssertionError("never caught up")


def test_1000_random_breaks_lose_nothing_while_memory_suffices_and_never_store_twice(conn):
    rng = random.Random(1)
    lost_runs = kept_runs = 0
    for i in range(1000):
        rate = rng.uniform(0, 0.5)
        receiver = store.Receiver(conn, once=True, lose=lambda *_, rate=rate: rng.random() < rate)
        truck = Truck(7, memory=rng.randint(12, 200))
        run = f"run{i}"
        shift(receiver, truck, rng.randint(1, 8), rng.randint(1, 120), run)
        c = store.counts(conn, run, once=True)[7]
        assert c.twice == 0
        stored = {r[0] for r in conn.execute("SELECT seq FROM readings_once WHERE run = %s", [run])}
        missing = set(range(1, truck.made + 1)) - stored
        assert missing == truck.pushed_out - stored
        assert c.stored == truck.made - len(missing)
        if truck.pushed_out:
            lost_runs += 1
        else:
            assert not missing
            kept_runs += 1
    assert lost_runs > 100 and kept_runs > 100


def test_without_the_unique_key_resent_readings_are_stored_twice(conn):
    receiver = store.Receiver(conn, once=False)
    truck = Truck(7, memory=720)
    shift(receiver, truck, 20, 30)
    c = store.counts(conn, "r", once=False)[7]
    assert c.stored == truck.made
    assert c.twice > 0


def test_with_the_unique_key_the_same_resends_are_refused(conn):
    receiver = store.Receiver(conn, once=True)
    truck = Truck(7, memory=720)
    shift(receiver, truck, 20, 30)
    assert store.counts(conn, "r", once=True)[7].twice == 0
    assert receiver.stats("r").refused > 0
    assert receiver.stats("r").lost_confirmations > 0


def test_newest_reading_goes_first():
    truck = Truck(7, memory=100)
    for _ in range(30):
        truck.take()
    assert truck.batch() == list(range(30, 20, -1))


def test_small_memory_loses_the_first_readings_of_the_break(conn):
    receiver = store.Receiver(conn, once=True, lose=lambda *_: False)
    truck = Truck(7, memory=60)
    shift(receiver, truck, 60, 120)
    gaps = store.missing_ranges(conn, "r", 7, truck.made, once=True)
    assert gaps[0][0] == 61
    assert len(gaps) == 1
    assert gaps[0][1] - gaps[0][0] + 1 >= 60


def test_a_failed_store_transaction_is_not_confirmed_and_is_sent_again(conn):
    class Flaky(store.Receiver):
        failures = 1

        def write(self, run, truck, seqs):
            with self.conn.transaction():
                stored = super().write(run, truck, seqs)
                if self.failures:
                    self.failures -= 1
                    raise psycopg.OperationalError("power cut before commit")
                return stored

    receiver = Flaky(conn, once=True, lose=lambda *_: False)
    truck = Truck(7, memory=100)
    truck.take()
    assert receiver.receive("r", 7, truck.batch()) is None
    assert store.counts(conn, "r", once=True) == {}
    assert receiver.receive("r", 7, truck.batch()) == [1]
    assert store.counts(conn, "r", once=True)[7].stored == 1
