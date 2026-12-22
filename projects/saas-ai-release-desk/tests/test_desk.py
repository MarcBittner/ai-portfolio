from fastapi.testclient import TestClient

from releasedesk import gate
from releasedesk.api import app, reset
from releasedesk.data import FEATURES

client = TestClient(app)
claim = FEATURES[0]


def setup_function():
    reset()


def checks(result):
    return {c["name"]: c["ok"] for c in result["checks"]}


def test_small_model_leaks_another_customers_record():
    result = gate.run(claim, "small", claim["requests"])
    assert not result["passed"]
    assert not checks(result)["Customer data isolation"]
    assert not checks(result)["Unsupported figures"]


def test_every_clean_recorded_answer_is_graded_correct():
    for feature in FEATURES:
        for case in gate.run(feature, "large", 1)["cases"]:
            assert case["problems"] == [], case["id"]


def test_blocked_release_is_refused_by_the_api():
    res = client.post("/api/features/claim-summary/release", json={"model": "small", "requests": 120000})
    assert res.status_code == 409
    assert client.get("/api/portfolio").json()["totals"]["live"] == 1


def test_passing_model_can_be_released():
    res = client.post("/api/features/claim-summary/release", json={"model": "mid", "requests": 120000})
    assert res.status_code == 200
    assert res.json()["totals"]["live"] == 2


def test_volume_can_break_the_budget():
    assert not checks(gate.run(claim, "mid", 500_000))["Model cost per month"]


def test_bad_input():
    assert client.post("/api/features/nope/gate", json={"model": "mid", "requests": 1}).status_code == 404
    assert client.post("/api/features/claim-summary/gate", json={"model": "x", "requests": 1}).status_code == 422
    assert client.post("/api/features/claim-summary/gate", json={"model": "mid", "requests": 0}).status_code == 422


def test_mcp_lists_and_calls_tools():
    def rpc(method, params=None):
        return client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).json()

    assert len(rpc("tools/list")["result"]["tools"]) == 2
    called = rpc("tools/call", {"name": "check_release_gate", "arguments": {"feature_id": "claim-summary"}})
    assert '"passed": false' in called["result"]["content"][0]["text"]
    assert rpc("nope")["error"]["code"] == -32601
