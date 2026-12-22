import pytest

from spend import devflow
from spend.api import store

KEY = {"x-api-key": "demo-ingest-key"}
DIFF = "--- a/infra.tf\n+++ b/infra.tf\n+ sku=gpu-h100-hour quantity=8\n"


def test_lake_meets_targets_on_seed_data(client):
    j = client.get("/api/lake").json()
    assert all(s["met"] for s in j["slos"]) and j["partitions"] == 65


def test_partial_new_day_breaks_completeness_only(client):
    row = {"ChargePeriodStart": "2026-12-19", "SubAccountName": "ci-build", "ServiceName": "Compute", "SkuId": "build-runner-hour", "BilledCost": 20, "ChargeCategory": "Usage"}
    client.post("/api/ingest", json={"rows": [row]}, headers=KEY)
    slos = {s["name"]: s for s in client.get("/api/lake").json()["slos"]}
    assert slos["freshness"]["met"] and not slos["completeness"]["met"]
    assert slos["completeness"]["gaps"] == ["2026-12-19"]


def test_stale_lake_misses_freshness(client):
    store.rows[:] = [r for r in store.rows if r["ChargePeriodStart"] < "2026-12-15"]
    slos = {s["name"]: s for s in client.get("/api/lake").json()["slos"]}
    assert not slos["freshness"]["met"]


def test_parse_diff_rejects_free_text_and_empty():
    with pytest.raises(ValueError, match="line 1"):
        devflow.parse_diff("+ please add gpus")
    with pytest.raises(ValueError, match="no added"):
        devflow.parse_diff("--- a\n+++ b\n unchanged")


def test_pr_review_over_budget_team_gets_no_zero_step(client):
    j = client.post("/api/pr-review", json={"team": "inference-platform", "diff": DIFF}).json()
    assert j["verdict"] == "block" and j["headroom"] < 0 and j["suggestion"] is None
    assert j["comment"]["source"] == "rule-based" and "over budget" in j["comment"]["text"]
    assert "0 x " not in j["comment"]["text"] and "$0 " not in j["comment"]["text"]


def test_pr_review_suggests_smaller_step_when_part_fits(client):
    big = "+ sku=cpu-general-hour quantity=200"
    j = client.post("/api/pr-review", json={"team": "web-services", "diff": big}).json()
    s = j["suggestion"]
    assert j["verdict"] == "block" and 0 < s["quantity"] < 200 and s["verdict"] != "block"


def test_pr_review_passes_small_change_without_suggestion(client):
    j = client.post("/api/pr-review", json={"team": "web-services", "diff": "+ sku=cpu-general-hour quantity=1"}).json()
    assert j["verdict"] == "pass" and j["suggestion"] is None


def test_pr_review_errors(client):
    assert client.post("/api/pr-review", json={"team": "nobody", "diff": DIFF}).status_code == 404
    assert client.post("/api/pr-review", json={"team": "ci-build", "diff": "+ sku=bitcoin quantity=1"}).status_code == 422
    assert client.post("/api/pr-review", json={"team": "ci-build", "diff": "nothing added"}).status_code == 422


def test_model_comment_with_invented_figure_is_replaced(client, monkeypatch):
    from gw import make_gateway
    srv = make_gateway("Ship it, it only costs $7 a month.")
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:" + str(srv.server_address[1]))
    j = client.post("/api/pr-review", json={"team": "inference-platform", "diff": DIFF}).json()
    assert j["comment"]["source"] == "rule-based" and "not in the price table" in j["comment"]["note"]
