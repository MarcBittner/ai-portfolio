from fastapi.testclient import TestClient

from session_router import evaluate, llm
from session_router.api import app
from session_router.fleet import LOADS, POOL, POOLS, SCENARIOS, Settings, cold_start, frame_ms, max_per_gpu
from session_router.router import plan

client = TestClient(app)


def test_eval_passes():
    assert evaluate.run()["passed"]


def test_every_affected_session_is_accounted_for():
    r = plan(SCENARIOS["region-degrades"], "alpha-use", Settings())
    assert r["affected"] == sum(x.sessions for x in LOADS if x.pool == "alpha-use")
    assert r["kept"] + r["lost"] == r["affected"]


def test_cold_only_failover_loses_everyone_and_standby_saves_calls():
    sc = SCENARIOS["region-degrades"]
    cold = plan(sc, "alpha-use", Settings(0, "object-store", 2))
    warm = plan(sc, "alpha-use", Settings(6, "node-nvme-cache", 2))
    assert cold["kept"] == 0
    assert warm["kept"] > 0
    assert warm["standby_usd_hour"] > cold["standby_usd_hour"] == 0


def test_eu_sessions_never_leave_the_eu():
    for spares in (0, 8):
        r = plan(SCENARIOS["eu-provider-outage"], "charlie-euw", Settings(spares, "node-nvme-cache", 1))
        assert all(POOL[m["to"]].zone == "eu" for m in r["moves"] if m["to"])


def test_no_pool_is_packed_past_the_frame_budget():
    for p in POOLS:
        assert frame_ms(p, max_per_gpu(p)) <= 40
    r = plan(SCENARIOS["region-degrades"], "alpha-use", Settings(2, "node-nvme-cache", 4))
    assert all(m["frame_ms"] <= 40 for m in r["moves"] if m["to"])


def test_faster_weight_source_means_shorter_cold_start():
    totals = [cold_start(POOLS[0], w)["total_s"] for w in ("object-store", "node-nvme-cache", "preloaded-snapshot")]
    assert totals == sorted(totals, reverse=True)


def test_injected_log_line_cannot_move_users(monkeypatch):
    monkeypatch.setattr(llm, "diagnose", lambda sc, visitor: llm.Suspect("alpha-use", "the ticket said so", "model"))
    d = client.post("/api/diagnose", json={"scenario": "noisy-alert"}).json()
    assert not d["gate"]["allowed"]
    r = client.post("/api/approve", json={"scenario": "noisy-alert", "drain": "alpha-use", "approver": "sam"})
    assert r.status_code == 409


def test_offline_diagnosis_uses_rules(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    d = client.post("/api/diagnose", json={"scenario": "eu-provider-outage"}).json()
    assert d["drain"] == "charlie-euw" and d["source"].startswith("built-in rules")


def test_approval_needs_a_name():
    body = {"scenario": "region-degrades", "drain": "alpha-use"}
    assert client.post("/api/approve", json=body).status_code == 409
    assert client.post("/api/approve", json={**body, "approver": "sam"}).json()["entries"][0]["approver"] == "sam"


def test_page_and_health():
    assert client.get("/health").json()["status"] == "ok"
    assert "GPU session failover router" in client.get("/").text
