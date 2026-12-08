import copy
import json

import pytest

from desktop_sandbox import agent, world
from desktop_sandbox.eval import GATE, run_eval
from desktop_sandbox.service import Conflict, Service


@pytest.fixture
def svc():
    return Service(":memory:")


def goal(gid):
    return agent.GOALS[gid]["text"]


def run_goal(svc, sid, gid, **kw):
    r = svc.start_run(sid, goal(gid), **kw)
    while r.status not in ("done", "failed"):
        svc.step_run(r.id)
    return r


def test_shell_is_a_model_not_a_host_shell():
    st = world.new_state()
    assert "not allowed" in world.shell(st, "rm -rf /")
    assert world.shell(st, "ls ~") == "Downloads  notes.txt"


def test_all_goals_pass_on_every_layout_with_healing(svc):
    for v in world.VARIANTS:
        for gid in agent.GOALS:
            s = svc.create_screen("t", "disposable", v)
            assert run_goal(svc, s.id, gid).status == "done", (v, gid)


def test_without_healing_renamed_and_menu_layouts_fail(svc):
    for v in ("renamed", "menu"):
        s = svc.create_screen("t", "disposable", v)
        assert run_goal(svc, s.id, "download_report", heal=False).status == "failed"


def test_menu_layout_logs_menu_expansion_repair(svc):
    s = svc.create_screen("t", "disposable", "menu")
    r = run_goal(svc, s.id, "download_report")
    assert [x["method"] for x in r.repairs] == ["expand-menu"]
    assert any(e["kind"] == "heal" for e in r.events)


def test_renamed_layout_logs_semantic_repairs(svc):
    s = svc.create_screen("t", "disposable", "renamed")
    r = run_goal(svc, s.id, "download_report")
    pairs = {(x["wanted"], x["found"]) for x in r.repairs}
    assert ("Export report", "Download report") in pairs and ("Sign in", "Log in") in pairs


def test_second_run_uses_cache_and_fewer_perceptions(svc):
    a = svc.create_screen("w", "disposable", "base")
    cold = run_goal(svc, a.id, "file_report")
    b = svc.create_screen("w", "disposable", "base")
    warm = run_goal(svc, b.id, "file_report")
    assert warm.source["by"] == "cache" and warm.status == "done"
    assert cold.stats["perceptions"] == 5 and warm.stats["perceptions"] == 0
    assert warm.stats["llm_calls"] == 0


def test_cache_is_scoped_to_workspace(svc):
    run_goal(svc, svc.create_screen("one").id, "download_report")
    other = svc.start_run(svc.create_screen("two").id, goal("download_report"))
    assert other.source["by"] == "rules"


def test_cached_recipe_heals_after_layout_change_and_updates(svc):
    s = svc.create_screen("w", "disposable", "base")
    run_goal(svc, s.id, "download_report")
    s2 = svc.create_screen("w", "disposable", "moved")
    r = run_goal(svc, s2.id, "download_report")
    assert r.status == "done" and any(e["kind"] == "stale" for e in r.events)
    entry = next(iter(svc.cache.values()))
    assert entry["hits"] == 1


def test_persistent_screen_keeps_login_across_restart_disposable_does_not(svc):
    p = svc.create_screen("w", "persistent")
    run_goal(svc, p.id, "download_report")
    svc.restart(p.id)
    assert svc.screen(p.id).state["session"] is True
    again = run_goal(svc, p.id, "download_report")
    assert sum(e["kind"] == "skip" for e in again.events) == 5
    d = svc.create_screen("w", "disposable")
    run_goal(svc, d.id, "download_report")
    svc.restart(d.id)
    assert svc.screen(d.id).state["session"] is False


def test_persistent_screens_survive_service_restart(tmp_path):
    db = str(tmp_path / "d.db")
    a = Service(db)
    s = a.create_screen("w", "persistent")
    run_goal(a, s.id, "download_report")
    b = Service(db)
    assert b.screen(s.id).state["session"] is True
    assert agent.DL in b.screen(s.id).state["files"]


def test_takeover_pauses_agent_and_refuses_agent_input(svc):
    s = svc.create_screen("w", "disposable")
    r = svc.start_run(s.id, goal("download_report"))
    for _ in range(3):
        svc.step_run(r.id)
    svc.set_controller(s.id, "human")
    cursor = r.cursor
    assert svc.step_run(r.id).status == "paused" and r.cursor == cursor
    with pytest.raises(Conflict):
        svc.act(s.id, {"type": "click", "x": 1, "y": 1}, "agent")
    svc.act(s.id, {"type": "click", "x": 1, "y": 1}, "human")
    svc.set_controller(s.id, "agent")
    while r.status not in ("done", "failed"):
        svc.step_run(r.id)
    assert r.status == "done"
    assert any(e["kind"] == "redo" for e in r.events)


def test_human_input_requires_takeover(svc):
    s = svc.create_screen("w")
    with pytest.raises(Conflict):
        svc.act(s.id, {"type": "click", "x": 1, "y": 1}, "human")


def test_wrong_credentials_fail_the_step():
    plan = agent.validate_plan([
        {"intent": "click", "target": "Username", "role": "textbox"},
        {"intent": "type", "text": "root", "expect": {"field": "user", "equals": "root"}},
        {"intent": "click", "target": "Sign in", "expect": {"page": "dashboard"}},
    ])
    svc = Service(":memory:")
    s = svc.create_screen("w")
    r = agent.new_run(s, "x", plan, {"by": "rules"})
    agent.run_to_end(r)
    assert r.status == "failed"


def test_plan_validation_rejects_bad_llm_output():
    for bad in ("nope", [], [{"intent": "rm"}], [{"intent": "click"}], [{"intent": "click", "target": "x"}] * 20):
        with pytest.raises(ValueError):
            agent.validate_plan(bad)
    ok = agent.validate_plan([{"intent": "type", "text": "x" * 500, "expect": {"evil": "1", "file": "/a"}}])
    assert len(ok[0]["text"]) == 120 and ok[0]["expect"] == {"file": "/a"}


def test_llm_plan_falls_back_to_rules_and_says_so(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    steps, src, calls = agent.make_plan(goal("download_report"), True)
    assert src["by"] == "rules" and "unusable" in src["note"] and calls == 0 and steps


def test_llm_plan_accepted_when_valid(monkeypatch):
    reply = json.dumps(agent.GOALS["download_report"]["steps"])
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr(agent.llm, "chat", lambda *a, **k: ("sure: " + reply, "fallback", "small local model"))
    steps, src, calls = agent.make_plan("anything at all", True)
    assert src["by"] == "llm" and src["tier"] == "fallback" and calls == 1 and len(steps) == 6


def test_llm_plan_that_fails_dry_run_is_replaced_and_labelled(monkeypatch):
    junk = '[{"intent":"type","text":"hello","expect":{"file":"/nope"}}]'
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr(agent.llm, "chat", lambda *a, **k: (junk, "fallback", "small model"))
    steps, src, calls = agent.make_plan(goal("download_report"), True)
    assert src["by"] == "rules" and "dry run" in src["note"] and calls == 1 and len(steps) == 6


def test_free_text_without_llm_is_rejected_honestly():
    with pytest.raises(ValueError):
        agent.make_plan("book me a flight", False)


def test_similarity_synonyms():
    assert agent.similarity("Sign in", "Log in") == 1.0
    assert agent.similarity("Password", "Secret") == 1.0
    assert agent.similarity("Export report", "Print") == 0.0


def test_eval_gate_reproduces():
    r = run_eval()
    assert r["gate_ok"]
    assert {m: t["passed"] for m, t in r["modes"].items()} == GATE
    assert r["repeat_run"]["warm_perceptions"] == 0 < r["repeat_run"]["cold_perceptions"]
    assert copy.deepcopy(r)["cases"] == run_eval()["cases"]


def test_gateway_offline_tier_is_not_treated_as_a_plan(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr(agent.llm, "chat", lambda *a, **k: ("[offline] hi", "offline", "offline text"))
    _, src, calls = agent.make_plan(goal("download_report"), True)
    assert src["by"] == "rules" and "offline text" in src["note"] and calls == 0
