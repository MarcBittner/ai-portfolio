import pytest
from fastapi.testclient import TestClient

from slowtrace import api_under_test, attribute, db, evaluate, investigate, llm, trial
from slowtrace.api import app

client = TestClient(app)


def opened(key):
    return client.post("/api/open", json={"scenario": key}).json()


@pytest.mark.parametrize("key,cause,page", [(k, c, p) for k, (c, p) in evaluate.TRUTH.items()])
def test_cause_and_page(key, cause, page):
    d = opened(key)
    assert d["found"]["cause"] == cause
    assert d["slo"]["page"] is page


def test_dropped_index_shows_a_full_scan():
    lines = "\n".join(opened("dropped_index")["evidence"]["lines"])
    assert api_under_test.RANGE_SQL in lines and "SCAN trades" in lines


@pytest.mark.parametrize("key", list(evaluate.TRUTH))
def test_only_the_matching_fix_passes(key):
    right = attribute.FIX_FOR[evaluate.TRUTH[key][0]]
    for fix in attribute.FIXES:
        assert client.post("/api/try", json={"scenario": key, "fix": fix}).json()["passed"] is (fix == right), fix


def test_trial_leaves_the_live_database_alone():
    sc = api_under_test.SCENARIOS["dropped_index"]
    assert trial.try_fix(sc, api_under_test.request(sc), "add_index")["same_answer"]
    assert any("SCAN" in line for line in db.plan(db.shared(False), api_under_test.RANGE_SQL, (1, 0, 100)))


def test_apply_needs_a_passing_fix_and_a_name():
    body = {"scenario": "dropped_index", "fix": "add_index"}
    assert not client.post("/api/apply", json=body).json()["applied"]
    assert client.post("/api/apply", json=body | {"approver": "Sam"}).json()["applied"]
    assert not client.post("/api/apply", json=body | {"fix": "paginate", "approver": "Sam"}).json()["applied"]


@pytest.mark.parametrize("reply,agrees", [('{"cause": "slow_query"}', True), ('{"cause": "network"}', False), ("no idea", False), ('{"cause": ["x"]}', False)])
def test_model_reply_is_checked(monkeypatch, reply, agrees):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Answer(reply, "fallback", "test-model", 1, 1))
    assert client.post("/api/investigate", json={"scenario": "dropped_index"}).json()["agrees"] is agrees


def test_without_a_model_it_says_so(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    sc = api_under_test.SCENARIOS["dropped_index"]
    trace = api_under_test.request(sc)
    assert investigate.investigate(trace, attribute.attribute([trace]))["answered"] is False


def test_eval_passes():
    assert evaluate.run()["passed"]


def test_pages_and_errors():
    assert client.get("/health").json()["ok"]
    assert "Which query" in client.get("/").text
    assert "FastBurn" in client.get("/api/rules.yaml").text
    assert client.post("/api/open", json={"scenario": "nope"}).status_code == 404
    assert client.post("/api/try", json={"scenario": "short_blip", "fix": "nope"}).status_code == 422
