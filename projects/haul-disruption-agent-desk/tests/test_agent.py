import json
import time

import httpx
import pytest

from hauldesk import llm
from hauldesk.agent import Agent
from hauldesk.desk import Desk, Refused
from hauldesk.store import Store


@pytest.fixture
def desk(tmp_path, monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    return Desk(Store(tmp_path / "x.db"))


def finish(desk, visit):
    for _ in range(400):
        run = desk.view(visit)["run"]
        if run["status"] != "running":
            return run
        time.sleep(0.02)
    raise AssertionError("run did not end")


def go(desk, visit, fault="none"):
    desk.start(visit, fault)
    return finish(desk, visit)


def test_plan_question_role_and_approval(desk):
    visit = desk.open()
    run = go(desk, visit)
    plan = run["result"]["plan"]
    assert plan["faults"] == []
    assert plan["ore"] == 8800
    assert plan["needs"] == "supervisor"
    assert run["result"]["closures"] == [{"road": "Ramp B", "from": "14:00", "to": "15:00", "why": "blast 14:30"}]
    with pytest.raises(Refused, match="still open"):
        desk.approve(visit, run["id"], "supervisor")
    desk.answer(visit, run["id"], 5, "fine")
    with pytest.raises(Refused, match="may move up to 3"):
        desk.approve(visit, run["id"], "dispatcher")
    desk.approve(visit, run["id"], "supervisor")
    desk.approve(visit, run["id"], "supervisor")
    assert len(desk.store.rows("SELECT * FROM sent")) == 1
    assert desk.view(visit)["positions"] == plan["assign"]


def test_answering_out_makes_another_plan(desk):
    visit = desk.open()
    run = go(desk, visit)
    desk.answer(visit, run["id"], 5, "out")
    plan = desk.view(visit)["run"]["result"]["plan"]
    assert "L4" not in plan["assign"].values()
    assert plan["faults"] == []


def test_a_new_line_makes_the_plan_stale_and_the_next_one_leaves_the_truck_out(desk):
    visit = desk.open()
    run = go(desk, visit)
    desk.answer(visit, run["id"], 5, "fine")
    desk.add_line(visit, "T02 tagged out, steering warning.")
    with pytest.raises(Refused, match="new line since"):
        desk.approve(visit, run["id"], "supervisor")
    run = go(desk, visit)
    assert "T02" not in run["result"]["plan"]["assign"]
    assert "T02" in run["result"]["out"]
    desk.approve(visit, run["id"], "supervisor")


def test_a_stopped_run_goes_on_without_doing_a_step_twice(desk):
    visit = desk.open()
    run = go(desk, visit, "crash")
    assert (run["status"], len(run["steps"])) == ("stopped", 4)
    # Another process opens the same file and knows nothing but the journal.
    other = Desk(Store(desk.store.path))
    other.resume(visit, run["id"])
    after = finish(other, visit)
    assert after["status"] == "done"
    assert [s["attempt"] for s in after["steps"]] == [1, 1, 1, 1, 2, 2, 2]
    assert after["steps"][:4] == run["steps"]
    plain = go(other, other.open())["result"]
    assert after["result"]["plan"] == plain["plan"]


def test_a_run_cut_off_by_a_server_restart_can_go_on(desk):
    visit = desk.open()
    with desk.store.change() as db:
        db.execute("INSERT INTO run (visit, status, fault, lines, now) VALUES (?, 'running', 'none', 5, 820)", (visit,))
    other = Desk(Store(desk.store.path))
    assert other.view(visit)["run"]["status"] == "stopped"
    other.resume(visit, other.view(visit)["run"]["id"])
    assert finish(other, visit)["result"]["plan"]


def test_a_silent_blast_schedule_closes_the_ramp_and_is_tried_three_times(desk):
    run = go(desk, desk.open(), "blast")
    step = next(s for s in run["steps"] if s["key"] == "blast_schedule")
    assert step["state"] == "failed"
    assert "3 tries" in step["note"]
    assert run["result"]["closures"] == [{"road": "Ramp B", "from": "13:40", "to": "15:40", "why": "blast time unknown"}]
    assert all(t["roads"].get("S1", "Ramp C") == "Ramp C" for t in run["result"]["plan"]["timeline"])


def test_a_repeating_model_is_cut_short(desk):
    run = go(desk, desk.open(), "loop")
    assert [s["key"] for s in run["steps"]].count("fleet_status") == 1
    note = next(s["note"] for s in run["steps"] if s["key"] == "guard")
    assert "again and again" in note
    assert "'weather_radar' is not a tool" in note
    assert run["result"]["plan"]["ore"] == 8800


def test_invented_facts_are_refused_and_the_plan_stays_the_same(desk):
    run = go(desk, desk.open(), "invented")
    assert len(run["result"]["dropped"]) == 3
    assert [o["line"] for o in run["result"]["open_lines"]] == [5]
    assert run["result"]["plan"]["ore"] == 8800


def model(monkeypatch, *replies):
    """Stands in for the gateway and keeps what was sent to it."""
    sent, queue = [], list(replies)

    def post(url, **kwargs):
        sent.append(kwargs["json"]["messages"][1]["content"])
        reply = queue.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return httpx.Response(200, json={"choices": [{"message": {"content": reply}}]}, request=httpx.Request("POST", url))

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.test")
    monkeypatch.setattr(llm.httpx, "post", post)
    return sent


def test_the_model_reads_and_never_sees_a_name(desk, monkeypatch):
    facts = [{"line": 1, "asset": "S3", "state": "down", "until": "17:00", "quote": "shovel down"}]
    sent = model(monkeypatch, '["procedures", "shift_log"]', "Here:\n```json\n" + json.dumps(facts) + "\n```")
    run = go(desk, desk.open())
    assert run["result"]["by"] == "The model"
    assert "Lindqvist" not in sent[1]
    # What the model left out is not lost: each such line is put to a person.
    assert [o["line"] for o in run["result"]["open_lines"]] == [2, 3, 4, 5]


@pytest.mark.parametrize("reply", [httpx.ReadTimeout("slow"), httpx.ConnectError("gone"), "I cannot help with that.", "[1, {", "{}"])
def test_a_failing_model_hands_over_to_the_rules(desk, monkeypatch, reply):
    model(monkeypatch, reply, reply)
    run = go(desk, desk.open())
    assert run["status"] == "done"
    assert run["result"]["by"].startswith("Fixed rules, because")
    assert {s["key"]: s["state"] for s in run["steps"]}["facts"] == "warn"
    assert run["result"]["plan"]["ore"] == 8800


def test_guard_limits():
    guard = Agent.guard
    calls, notes = guard(["procedures", {"x": 1}, *[f"tool{n}" for n in range(20)]])
    assert calls == ["procedures", "shift_log", "fleet_status", "blast_schedule"]
    assert any("stopped after 8" in n for n in notes)
