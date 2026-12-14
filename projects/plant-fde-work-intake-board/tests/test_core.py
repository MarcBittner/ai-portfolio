from fdeboard import ask, evaluate, extract, metrics, plan, score
from fdeboard.data import INTAKE


def test_rules_read_changeover_hours():
    f = extract.by_rules(INTAKE[2]["text"])
    assert f["loss"] == "changeover" and f["hours_per_week"] == 15.0 and not f["data_source_digital"]


def test_rules_read_scope_and_no_loss():
    assert extract.by_rules(INTAKE[6]["text"])["scope"] == "whole-plant"
    assert extract.by_rules(INTAKE[7]["text"])["loss"] is None


def test_validate_rejects_bad_model_fields():
    assert extract.validate({"loss": "magic"}) is None
    assert extract.validate({"loss": "quality", "extra": 1}) is None
    assert extract.validate({"loss": "quality", "hours_per_week": 500}) is None
    assert extract.validate({"loss": "quality", "hours_per_week": True}) is None
    assert extract.validate({"loss": "quality", "systems": ["TOASTER"]}) is None
    assert extract.validate({"loss": "quality", "hours_per_week": 4, "systems": ["MES"]})["data_source_digital"] is True


def test_score_weights_and_bounds():
    f = {"loss": "downtime", "hours_per_week": 30, "systems": ["MES"], "data_source_digital": True, "scope": "single-process"}
    s = score.score(f)
    assert s["impact"] == 1.0 and s["feasibility"] == 0.85 and s["priority"] == round(100 * (0.5 + 0.3 * 0.85 + 0.2), 1)


def test_whole_plant_is_split_not_ranked():
    out = ask.triage_backlog()
    assert [r["id"] for r in out["other"]] == ["R-107", "R-108"]
    assert {r["kind"] for r in out["other"]} == {"split_first", "not_a_digital_opportunity"}
    assert all("assignment" in r for r in out["ranked"])


def test_ranking_is_sorted_and_capacity_is_respected():
    out = ask.triage_backlog()
    pri = [r["score"]["priority"] for r in out["ranked"]]
    assert pri == sorted(pri, reverse=True)
    used: dict[str, float] = {}
    for r in out["ranked"]:
        e = r["assignment"]["engineer"]
        if e:
            used[e] = used.get(e, 0) + r["effort_weeks"]
    free = {c["name"]: c["weeks_free"] for c in out["capacity"]}
    assert all(used[k] <= free[k] for k in used)
    assert any(r["assignment"]["engineer"] is None for r in out["ranked"])


def test_travel_flag_when_engineer_is_at_another_site():
    out = ask.triage_backlog()
    r = next(x for x in out["ranked"] if x["id"] == "R-103")
    assert r["assignment"]["travel"] is True


def test_gates_add_change_control_for_plant_systems():
    assert any("change-control" in g for g in plan.gates({"systems": ["MES"]}))
    assert not any("change-control" in g for g in plan.gates({"systems": ["spreadsheet"]}))


def test_shipped_verdicts():
    v = {m["id"]: m["status"] for m in metrics.review_all()}
    assert v == {"S-01": "on_track", "S-02": "too_early", "S-03": "missed"}


def test_eval_gate_passes():
    e = evaluate.run()
    assert e["gate_ok"] and not e["misses"]


def test_read_report_without_gateway_uses_rules(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    r = ask.read_report("Scale readings are copied by hand into a spreadsheet, 5 hours a week.", "harbor", True)
    assert r["source"] == "rules" and r["model"]["tier"] == "offline" and "rule-based" in r["model"]["label"]
    assert r["result"]["kind"] == "rank"


def test_bad_model_fields_fall_back_to_rules(monkeypatch):
    from fdeboard import llm

    monkeypatch.setattr(llm, "fields_from_model", lambda t, v="": llm.Reply({"loss": "magic"}, "fallback", "stub"))
    r = ask.read_report("Press stops 6 hours a week waiting on maintenance.", "ridgeline", True)
    assert r["source"] == "rules" and r["model"]["rejected"] is True


def test_good_model_fields_are_used(monkeypatch):
    from fdeboard import llm

    ok = {"loss": "downtime", "hours_per_week": 6, "systems": ["MES"], "data_source_digital": True, "scope": "single-process"}
    monkeypatch.setattr(llm, "fields_from_model", lambda t, v="": llm.Reply(ok, "fallback", "stub"))
    r = ask.read_report("Press stops 6 hours a week waiting on maintenance.", "ridgeline", True)
    assert r["source"] == "model" and r["model"]["agrees"] is True
