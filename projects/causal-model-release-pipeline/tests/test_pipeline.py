from cmrp import data, evaluation, pipeline


def test_release_cycle_promote_drift_retrain_rollback():
    s = pipeline.Session()
    first = s.run("regime_a")
    assert first["decision"] == "promoted" and s.champion == 1
    before = s.effect("spend", "signups", 10)
    assert s.drift("regime_a")["fired"] is False
    d = s.drift("regime_b")
    assert d["fired"] and d["edge_diff"] >= pipeline.DRIFT_EDGES
    stale = s.effect("spend", "signups", 10)
    assert stale["world"] == "b" and stale["error"] > 0.3 > before["error"]
    second = s.run("regime_b")
    assert second["decision"] == "promoted" and s.champion == 2
    assert s.effect("spend", "signups", 10)["error"] < 0.15
    assert s.versions[0]["status"] == "retired"
    assert s.rollback() == {"ok": True, "champion": 1}
    assert s.versions[1]["status"] == "rolled back"


def test_bad_units_blocked_before_training():
    s = pipeline.Session()
    r = s.run("bad_units")
    assert r["decision"] == "blocked" and not s.versions and len(r["stages"]) == 1


def test_tiny_batch_rejected_and_champion_unchanged():
    s = pipeline.Session()
    s.run("regime_a")
    r = s.run("tiny")
    assert r["decision"] == "rejected" and s.champion == 1
    assert s.versions[1]["status"] == "rejected"
    failed = {c["name"] for c in r["stages"][2]["checks"] if not c["ok"]}
    assert "training rows" in failed


def test_gate_compares_against_champion():
    s = pipeline.Session()
    s.run("regime_a")
    gate = s.run("regime_b")["stages"][2]
    assert gate["against"] == "v1" and any(c["name"] == "forecast vs champion" for c in gate["checks"])


def test_rollback_without_history():
    assert pipeline.Session().rollback()["ok"] is False


def test_window_failing_contract_is_not_compared():
    s = pipeline.Session()
    s.run("regime_a")
    assert s.drift("bad_units")["blocked"] is True
    assert data.BATCHES["bad_units"]["bad"] == "units"


def test_eval_every_row_correct():
    e = evaluation.evaluate()
    assert all(v["correct"] == v["total"] for v in e["summary"].values()), e["summary"]
