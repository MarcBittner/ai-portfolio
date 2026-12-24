from datetime import datetime

from fastapi.testclient import TestClient

from caredata import contracts, engine
from caredata.app import app


def failing(result):
    return [t["name"] for t in result["tests"] if t["failures"]]


def test_history_publishes_with_all_tests_passing():
    result = engine.run([])
    assert result["steps"][0]["published"] and not result["quarantine"]
    assert failing(result) == []
    assert result["marts"]["summary"]["requests"] == 720


def test_claims_format_change_is_quarantined_then_loaded_under_v2():
    before = engine.run(["claims_format"])
    assert before["steps"][1]["published"]
    assert {q["source"] for q in before["quarantine"]} == {"claims"}
    after = engine.run(["claims_format"], claims_version=2)
    assert after["quarantine"] == []
    assert after["marts"]["claims"]["claim_lines"] == before["marts"]["claims"]["claim_lines"] + len(before["quarantine"])


def test_resent_visits_block_publish_and_keep_the_last_good_numbers():
    base = engine.run([])
    blocked = engine.run(["visit_replay"])
    step = blocked["steps"][1]
    assert not step["published"] and step["failed"] == ["no_double_booked_visit"]
    assert "fct_time_to_care" in step["alerts"][0]["blocked"]
    assert blocked["marts"]["summary"] == base["marts"]["summary"]
    fixed = engine.run(["visit_replay"], rules=["dedupe_visits"])
    assert fixed["steps"][1]["published"]
    assert fixed["marts"]["summary"]["requests"] > base["marts"]["summary"]["requests"]


def test_bad_device_readings_are_set_aside():
    result = engine.run(["device_clock"])
    reasons = [r for q in result["quarantine"] for r in q["reasons"]]
    assert len(reasons) == 14
    assert result["steps"][1]["published"]


def test_features_use_only_what_had_arrived():
    result = engine.run([])
    assert "features_use_only_the_past" not in failing(result)
    assert result["marts"]["leak"]["differ"] > 0


def test_a_resend_of_a_loaded_key_adds_nothing():
    contract = contracts.load("model_scores")
    rows = [{"visit_id": "V-1", "score": 0.5}]
    seen: set = set()
    assert len(contracts.apply(contract, rows, datetime(2026, 12, 1), seen)[0]) == 1
    assert contracts.apply(contract, rows, datetime(2026, 12, 1), seen) == ([], [])


def test_unexpected_field_is_rejected():
    rows = [{"visit_id": "V-1", "score": 0.5, "ssn": "x"}]
    ok, bad = contracts.apply(contracts.load("model_scores"), rows, datetime(2026, 12, 1), set())
    assert not ok and bad[0]["reasons"] == ["unexpected field ssn"]


def test_api():
    with TestClient(app) as client:
        assert client.get("/health").json() == {"ok": True}
        assert "time-to-care" in client.get("/").text
        assert client.post("/api/run", json={"deliveries": ["visit_replay"]}).status_code == 200
        names = [n["name"] for n in client.get("/api/lineage").json()]
        assert "ml_visit_features" in names and "claims" in names
