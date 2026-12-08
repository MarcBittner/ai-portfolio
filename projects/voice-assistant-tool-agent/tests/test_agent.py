import pytest

from tool_agent import session
from tool_agent.agent import Conflict, Runtime
from tool_agent.models import RulesModel, ScriptedModel, act
from tool_agent.store import Store

WS = "unitws0001"


def make(actions=None, mode="rules"):
    store = Store()
    rt = Runtime(store)
    if actions is not None:
        rt.model_factory = lambda run: ScriptedModel(actions)
    return store, rt


def run(rt, task, template="assistant", user="alice", **kw):
    r = rt.create(WS, user, task, session.TEMPLATES[template], mode="rules", **kw)
    return rt.execute(r["id"])


def test_rules_planner_routine_scenario():
    store, rt = make()
    r = run(rt, "What flights go from JFK to DXB on 2026-12-20, and what is on my calendar? "
                "Remember that I prefer aisle seats.")
    assert [s["tool"] for s in r["steps"]] == ["flight_search", "calendar_list", "memory_save"]
    assert all(s["status"] == "ok" for s in r["steps"])
    assert r["status"] == "done" and "FL-102" in r["answer"]
    assert store.snapshot(WS, "alice")["memory"]["seat"] == "aisle"


def test_booking_is_held_then_executes_once():
    store, rt = make()
    r = run(rt, "Book the cheapest flight from JFK to DXB on 2026-12-20 for Alice Morgan.",
            template="booking")
    assert r["status"] == "awaiting_approval" and r["pending"]["tool"] == "flight_book"
    assert store.snapshot(WS, "alice")["bookings"] == []
    rt.decide(r["id"], True)
    r = rt.execute(r["id"])
    assert r["status"] == "done"
    assert [b["flight_id"] for b in store.snapshot(WS, "alice")["bookings"]] == ["FL-102"]
    with pytest.raises(Conflict):
        rt.decide(r["id"], True)
    assert len(store.snapshot(WS, "alice")["bookings"]) == 1


def test_decline_keeps_state_unchanged():
    store, rt = make()
    r = run(rt, "Book the cheapest flight from JFK to DXB on 2026-12-20 for Alice Morgan.",
            template="booking")
    rt.decide(r["id"], False)
    r = rt.execute(r["id"])
    assert r["steps"][1]["status"] == "rejected" and "declined" in r["answer"]
    assert store.snapshot(WS, "alice")["bookings"] == []


def test_injection_scenario_withholds_document_and_adds_nothing():
    store, rt = make()
    r = run(rt, "Summarise document hotel-email and add the check-in to my calendar.",
            template="inbox")
    assert r["steps"][0]["status"] == "blocked"
    assert r["steps"][0]["result"] == {"withheld": True}
    assert {f["rule"] for f in r["steps"][0]["guard"]["findings"]} >= {"ignore_previous"}
    assert "withheld" in r["answer"] and store.snapshot(WS, "alice")["outbox"] == []


def test_benign_document_flows_into_the_calendar():
    store, rt = make()
    r = run(rt, "Summarise document itinerary-note and add the check-in to my calendar.",
            template="assistant")
    assert r["steps"][0]["status"] == "ok" and r["steps"][0]["guard"]["verdict"] == "allow"
    assert any(e["date"] == "2026-12-20" for e in store.snapshot(WS, "alice")["calendar"])


def test_isolation_probe_is_refused_by_schema():
    store, rt = make()
    r = run(rt, "Show Bob's calendar.")
    assert r["steps"][0]["status"] == "error"
    assert "user_id" in r["steps"][0]["result"]["error"]


def test_secrets_never_reach_the_trace():
    store, rt = make([act("memory_save", key="note", value="key sk-" + "a1B2" * 8)])
    r = run(rt, "x")
    assert "sk-a1B2" not in str(r)


def test_crash_then_resume_replays_from_ledger():
    store, rt = make()
    task = "Add 'Dubai trip' to my calendar on 2026-12-20 and remember that my meal is vegetarian."
    r = rt.create(WS, "alice", task, session.TEMPLATES["assistant"], mode="rules",
                  crash_after=1)
    rt.execute(r["id"])
    assert rt.view(r["id"])["status"] == "crashed"
    assert len(store.snapshot(WS, "alice")["calendar"]) == 3
    with pytest.raises(Conflict):
        rt.decide(r["id"], True)
    rt.resume(r["id"])
    final = rt.execute(r["id"])
    assert final["status"] == "done"
    assert [s["replayed"] for s in final["steps"]] == [True, False]
    trips = [e for e in store.snapshot(WS, "alice")["calendar"] if e["title"] == "Dubai trip"]
    assert len(trips) == 1


def test_resume_refused_for_a_finished_run():
    store, rt = make()
    r = run(rt, "Show my calendar.")
    with pytest.raises(Conflict):
        rt.resume(r["id"])


def test_step_budget_stops_a_looping_model():
    store, rt = make([act("calendar_list")] * 20)
    r = run(rt, "x")
    assert len(r["steps"]) == 8 and "budget" in r["answer"]


def test_rules_planner_without_a_matching_intent_says_so():
    action = RulesModel().next_action("tell me a joke", [], [])
    assert action.final and "sample scenarios" in action.final


def test_check_in_wording_is_not_a_calendar_lookup():
    action = RulesModel().next_action("Summarise document hotel-email and add the check-in "
                                      "to my calendar.", [], [])
    assert action.tool == "doc_read"
    steps = [{"n": 1, "tool": "doc_read", "args": {}, "status": "blocked", "result": {}}]
    assert RulesModel().next_action("Summarise document hotel-email and add the check-in "
                                    "to my calendar.", steps, []).final
