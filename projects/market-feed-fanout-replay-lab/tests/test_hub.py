import asyncio

from feedlab.hub import Hub
from feedlab.ticks import TickGen


def _fill(hub, n, gen=None):
    gen = gen or TickGen(1)
    for _ in range(n):
        hub.publish(gen.next())


def test_sequence_numbers_are_contiguous():
    hub = Hub()
    _fill(hub, 100)
    assert [m["seq"] for m in hub.ring] == list(range(1, 101))


def test_slow_subscriber_drops_oldest_and_reports_exact_gap():
    async def run():
        hub = Hub()
        sub = hub.subscribe("s", None, cap=8)
        _fill(hub, 20)
        got = [sub.q.get_nowait()["seq"] for _ in range(sub.q.qsize())]
        return sub, got

    sub, got = asyncio.run(run())
    assert got == list(range(13, 21))
    assert sub.dropped == 12
    assert sub.take_gap() == [1, 12]
    assert sub.take_gap() is None


def test_replay_fills_the_gap_without_duplicates():
    hub = Hub()
    _fill(hub, 50)
    r = hub.replay(10, 20)
    assert [m["seq"] for m in r["ticks"]] == list(range(10, 21))
    assert not r["truncated"]


def test_replay_reports_truncation_when_ring_has_moved_on():
    hub = Hub(ring=10)
    _fill(hub, 50)
    r = hub.replay(5)
    assert r["truncated"] and r["oldest_available"] == 41


def test_symbol_filter_applies_to_live_and_replay():
    async def run():
        hub = Hub()
        sub = hub.subscribe("s", {"ACME"})
        _fill(hub, 200)
        return hub, sub

    hub, sub = asyncio.run(run())
    assert sub.q.qsize() and all(m["sym"] == "ACME" for m in list(sub.q._queue))
    assert all(m["sym"] == "ACME" for m in hub.replay(1, None, {"ACME"})["ticks"])


def test_latency_is_recorded_per_subscriber_and_globally():
    hub = Hub()
    sub = hub.subscribe("s", None)
    msg = hub.publish(TickGen(1).next())
    us = hub.record_latency(sub, msg)
    assert us >= 0 and sub.delivered == 1 and hub.stats()["max_us"] >= 0
