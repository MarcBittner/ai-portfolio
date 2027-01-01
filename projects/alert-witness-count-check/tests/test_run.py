"""Coordination: side by side where it can be, a deadline, a second try, and no sleeping in tests."""

import asyncio

from witnesscheck.models import Finding
from witnesscheck.run import VirtualClock, investigate


def answer(agent, given):
    return Finding(agent=agent, says="harmless", claim="c", cites=[], given=[given.agent] if given else [])


def run(delays, decide=lambda f: sorted(f), deadline=30):
    clock = VirtualClock()

    async def ask(agent, given, attempt):
        delay = delays[agent]
        if isinstance(delay, list):
            delay = delay[attempt - 1]
        await clock.sleep(delay)
        return answer(agent, given)

    return asyncio.run(clock.run(investigate(ask, decide, clock, deadline)))


def test_signins_and_programs_run_side_by_side_and_connections_waits_for_programs():
    out = run({"signins": 5, "programs": 7, "connections": 3})
    asked = {(e["agent"], e["at"]) for e in out.log if e["event"] == "asked"}
    assert asked == {("signins", 0), ("programs", 0), ("connections", 7)}
    assert out.findings["connections"].given == ["programs"]


def test_a_silent_agent_gets_a_second_try_then_its_place_is_marked_missing():
    out = run({"signins": 2, "programs": 10**9, "connections": 3})
    assert "programs" not in out.findings and out.findings["connections"].given == []
    assert [e["event"] for e in out.log if e["agent"] == "programs"] == [
        "asked", "no answer", "asked", "no answer", "marked missing"]


def test_the_second_try_can_recover():
    out = run({"signins": 2, "programs": [10**9, 4], "connections": 3})
    assert "programs" in out.findings


def test_a_late_answer_is_logged_and_changes_nothing():
    out = run({"signins": 65, "programs": 1, "connections": 1})
    assert "signins" not in out.findings
    assert out.result == ["connections", "programs"]
    assert any(e["event"] == "late answer, ignored" and e["agent"] == "signins" for e in out.log)


def test_the_order_of_answers_never_changes_the_verdict():
    seen = set()
    for a, b in ((1, 9), (9, 1), (5, 5)):
        out = run({"signins": a, "programs": b, "connections": 2},
                  decide=lambda f: tuple(sorted((k, v.says) for k, v in f.items())))
        seen.add(out.result)
    assert len(seen) == 1
