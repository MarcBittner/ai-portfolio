import pytest
from fastapi.testclient import TestClient

from adslo import adserver, attribute, evaluate, investigate, llm, trial
from adslo.api import app

client = TestClient(app)


def opened(key):
    return client.post("/api/open", json={"scenario": key}).json()


@pytest.mark.parametrize("key,cause,page", [(k, c, p) for k, (c, p) in evaluate.TRUTH.items()])
def test_cause_and_page(key, cause, page):
    d = opened(key)
    assert d["found"]["cause"] == cause
    assert d["slo"]["page"] is page


@pytest.mark.parametrize("key", list(evaluate.TRUTH))
def test_only_the_matching_fix_passes(key):
    right = attribute.FIX_FOR[evaluate.TRUTH[key][0]]
    for fix in attribute.FIXES:
        assert client.post("/api/try", json={"scenario": key, "fix": fix}).json()["passed"] is (fix == right), fix


def test_index_picks_the_same_line_item_as_a_full_scan():
    for country in adserver.COUNTRIES[:3]:
        for device in adserver.DEVICES[:3]:
            scanned, n_scan = adserver.select(country, device, indexed=False)
            indexed, n_index = adserver.select(country, device, indexed=True)
            assert scanned == indexed and n_index < n_scan == adserver.LINE_ITEMS_N


def test_cold_cache_replay_starts_empty_and_fills():
    replay = adserver.cold_replay(4000)
    assert replay[0][1] is False
    early = sum(h for _, h in replay[:500]) / 500
    late = sum(h for _, h in replay[-500:]) / 500
    assert early < late


def test_auction_drops_late_bids():
    bids = [{"partner": "a", "ms": 20, "cpm": 5.0}, {"partner": "b", "ms": 200, "cpm": 9.0}, {"partner": "c", "ms": 30, "cpm": 4.0}]
    assert adserver.auction(bids, 1.0, 250)[0]["partner"] == "b"
    winner, price = adserver.auction(bids, 1.0, 60)
    assert winner["partner"] == "a" and price == 4.0


def test_slow_partner_cap_keeps_revenue():
    kept, _ = trial.revenue_kept(adserver.SCENARIOS["slow_bidder"], trial.CAPPED_WAIT_MS)
    assert trial.REVENUE_KEPT_MIN <= kept <= 1.0


def test_throttle_gap_is_time_no_span_covers():
    d = opened("cpu_throttle")
    gap = next(s for s in d["trace"]["spans"] if s["kind"] == "gap")
    assert gap["id"] == d["found"]["span_id"] and gap["ms"] >= 90
    assert "not running" in "\n".join(d["evidence"]["lines"])


def test_apply_needs_a_passing_fix_and_a_name():
    body = {"scenario": "cold_cache", "fix": "warm_cache"}
    assert not client.post("/api/apply", json=body).json()["applied"]
    assert client.post("/api/apply", json=body | {"approver": "Sam"}).json()["applied"]
    assert not client.post("/api/apply", json=body | {"fix": "index_rules", "approver": "Sam"}).json()["applied"]


def test_trial_shows_the_manifest_change():
    r = client.post("/api/try", json={"scenario": "cold_cache", "fix": "warm_cache"}).json()
    assert "PodDisruptionBudget" in r["change"]


@pytest.mark.parametrize("reply,agrees", [('{"cause": "cache_miss"}', True), ('{"cause": "cpu_throttle"}', False), ("no idea", False), ('{"cause": ["x"]}', False)])
def test_model_reply_is_checked(monkeypatch, reply, agrees):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Answer(reply, "fallback", "test-model", 1, 1))
    assert client.post("/api/investigate", json={"scenario": "cold_cache"}).json()["agrees"] is agrees


def test_without_a_model_it_says_so(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    sc = adserver.SCENARIOS["rule_scan"]
    trace = adserver.request(sc)
    assert investigate.investigate(trace, attribute.attribute([trace]))["answered"] is False


def test_eval_passes():
    assert evaluate.run()["passed"]


def test_pages_and_errors():
    assert client.get("/health").json()["ok"]
    assert "100 ms" in client.get("/").text
    rules = client.get("/api/rules.yaml").text
    assert "AdDecisionLatencyFastBurn" in rules and "cfs_throttled" in rules
    assert client.post("/api/open", json={"scenario": "nope"}).status_code == 404
    assert client.post("/api/try", json={"scenario": "short_blip", "fix": "nope"}).status_code == 422
