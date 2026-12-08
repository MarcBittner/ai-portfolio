import json

import pytest

from scraper_agent import target
from scraper_agent.agent import Memory, Run, agent
from scraper_agent.eval import evaluate
from scraper_agent.extract import ParseError, induce, parse_value, run_spec, validate


def go(goal, variant, mem, llm=None):
    events = list(agent(Run(goal, variant, mem, llm=llm)))
    return events, events[-1]


def test_parse_formats_are_strict():
    assert parse_value("money", "$1,204.50", "us") == 1204.5
    assert parse_value("money", "1.204,50 CHF", "eu") == 1204.5
    assert parse_value("date", "30.11.2026", "eu") == "2026-11-30"
    with pytest.raises(ParseError):
        parse_value("pct", "1,2 %", "us")
    with pytest.raises(ParseError):
        parse_value("pct", "+1.2%", "eu")
    with pytest.raises(ParseError):
        parse_value("ticker", "nrth", "us")


@pytest.mark.parametrize("goal", list(target.GOALS))
@pytest.mark.parametrize("variant", list(target.VARIANTS))
def test_induction_matches_truth_on_every_layout(goal, variant):
    html = target.render(goal, variant)[1]
    ind = induce(html, goal, target.truth(goal))
    assert ind.spec is not None
    res = run_spec(html, ind.spec, target.GOALS[goal]["fields"])
    assert not validate(res, goal, target.truth(goal))
    mem = Memory()
    _, r = go(goal, variant, mem)
    assert r["ok"] and r["matches_truth"]


def test_protected_page_serves_challenge_to_bare_client_only():
    assert target.is_challenge(target.render("filings", "base", "scraper-agent/1.0")[1])
    assert not target.is_challenge(target.render("filings", "base", "Mozilla/5.0")[1])
    assert not target.is_challenge(target.render("holdings", "base", "scraper-agent/1.0")[1])


def test_agent_escalates_client_profile_and_caches_it():
    mem = Memory()
    ev, r = go("filings", "base", mem)
    assert any(e["kind"] == "fetch" and e.get("warn") for e in ev)
    assert mem.cache["filings"]["profile"] == "browser"
    ev2, r2 = go("filings", "base", mem)
    assert not any(e.get("warn") for e in ev2)
    assert r2["metrics"]["steps"] < r["metrics"]["steps"]


@pytest.mark.parametrize("variant", ["renamed", "restructured", "locale"])
def test_break_is_detected_and_healed_with_logged_diff(variant):
    mem = Memory()
    go("holdings", "base", mem)
    before = mem.cache["holdings"]["version"]
    ev, r = go("holdings", variant, mem)
    assert r["ok"] and r["repaired"] and r["matches_truth"]
    assert any(e["kind"] == "validate" and e.get("warn") for e in ev)
    assert mem.repairs and mem.repairs[-1]["variant"] == variant
    assert "+" in mem.repairs[-1]["diff"]
    assert mem.cache["holdings"]["version"] == before + 1


def test_locale_drift_is_silent_for_selectors_but_caught_by_history():
    mem = Memory()
    go("holdings", "base", mem)
    html = target.render("holdings", "locale")[1]
    res = run_spec(html, mem.cache["holdings"]["spec"], target.GOALS["holdings"]["fields"])
    assert res["matched"] == 8
    codes = {i["code"] for i in validate(res, "holdings", target.truth("holdings"))}
    assert "value_drift" in codes


def test_model_proposal_used_only_when_it_validates():
    good = {"rows": "table.tbl tr.pos", "fields": {
        "ticker": "td.c-ticker", "company": "td.c-company", "shares": "td.c-shares",
        "price": "td.c-price", "change_pct": "td.c-change_pct"}}
    calls = []

    def llm_good(system, prompt):
        calls.append(prompt)
        return {"text": "```json\n" + json.dumps(good) + "\n```", "tier": "fallback",
                "label": "small model", "ms": 5}

    ev, r = go("holdings", "base", Memory(), llm_good)
    assert r["ok"] and r["metrics"]["llm_calls"] == 1
    assert any(e["kind"] == "write" and e["title"].startswith("Model wrote") for e in ev)

    bad = {**good, "fields": {**good["fields"], "price": "td.nope"}}
    ev, r = go("holdings", "base", Memory(),
               lambda s, p: {"text": json.dumps(bad), "tier": "fallback", "label": "m", "ms": 5})
    assert r["ok"] and r["matches_truth"]
    assert any("rejected by validation" in e["title"] for e in ev)

    ev, r = go("holdings", "base", Memory(),
               lambda s, p: {"text": "offline text", "tier": "offline", "label": "x", "ms": 1})
    assert r["ok"] and any("offline tier" in e["title"] for e in ev)

    ev, r = go("holdings", "base", Memory(), lambda s, p: {"error": "gateway HTTP 429", "ms": 1})
    assert r["ok"] and any("gateway HTTP 429" in e["title"] for e in ev)


def test_cached_replay_makes_no_model_call():
    mem = Memory()
    go("earnings", "base", mem)
    calls = []
    _, r = go("earnings", "base", mem, lambda s, p: calls.append(p))
    assert not calls and r["metrics"]["llm_calls"] == 0


def test_broken_human_edit_is_healed_by_the_agent():
    mem = Memory()
    go("holdings", "base", mem)
    mem.override["holdings"] = {"rows": "div.nothing", "fields": {}, "normalize": {}}
    ev, r = go("holdings", "base", mem)
    assert any(e["kind"] == "human" for e in ev)
    assert r["ok"] and r["repaired"] and r["matches_truth"]


def test_eval_gate_passes_offline():
    out = evaluate()
    assert out["summary"]["gate"], out["summary"]
    assert out["summary"]["cases"] == 12


def test_failing_gateway_is_skipped_for_the_rest_of_the_window():
    mem = Memory()
    calls = []

    def down(s, p):
        calls.append(1)
        return {"error": "gateway unreachable (TimeoutError)", "ms": 20000}

    go("holdings", "base", mem, down)
    ev, r = go("earnings", "base", mem, down)
    assert len(calls) == 1 and r["ok"]
    assert any(e["kind"] == "llm" and "skipped" in e["title"] for e in ev)
