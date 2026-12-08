import pytest
from fastapi.testclient import TestClient

from farm import evalrun, report
from farm.api import app
from farm.data import seed_pools
from farm.detect import detect
from farm.flaky import TESTS
from farm.planner import Session

client = TestClient(app)
ALL_TESTS = {t for ts in TESTS.values() for t in ts}


def h(sid):
    return {"x-session": sid}


def test_apply_requires_approval():
    s = Session()
    s.analyze()
    with pytest.raises(PermissionError, match="approval is required"):
        s.apply("C1")


def test_plan_clears_every_finding():
    s = Session()
    s.analyze()
    assert len(s.changes) == 5
    for cid in list(s.changes):
        s.approve(cid)
        s.apply(cid)
    assert detect(s.pools) == []


def test_oversized_change_cannot_be_approved():
    s = Session()
    c = s.propose("chromium-linux", "slots_per_worker", "4")
    assert c.blast["workers"] == 32 and not c.blast["ok"]
    with pytest.raises(PermissionError, match="blast-radius"):
        s.approve(c.id)


def test_two_pool_limit_is_enforced():
    from farm.planner import blast_radius
    pools = seed_pools()
    ops = [{"pool": n, "field": "warm_min", "from": 0, "to": 1}
           for n in ("chromium-linux", "ios-sim", "android-emu")]
    assert "3 pools" in blast_radius(pools, ops)["reasons"][0]


@pytest.mark.parametrize("pool,field,to,msg", [
    ("nope", "warm_min", "1", "unknown pool"),
    ("ios-sim", "spot_share", "0.5", "cannot run on spot"),
    ("ios-sim", "warm_min", "99", "exceeds max_workers"),
    ("ios-sim", "colour", "1", "field must be"),
    ("ios-sim", "max_workers", "abc", "invalid value"),
])
def test_bad_proposals_rejected(pool, field, to, msg):
    with pytest.raises(ValueError, match=msg):
        Session().propose(pool, field, to)


def test_api_flow_and_session_isolation():
    r = client.post("/api/analyze", headers=h("a")).json()
    assert len(r["changes"]) == 5 and len(r["findings"]) == 5
    assert client.post("/api/changes/C1/apply", headers=h("a")).status_code == 409
    assert client.post("/api/changes/C1/approve", headers=h("a")).status_code == 200
    done = client.post("/api/changes/C1/apply", headers=h("a")).json()
    assert "queue-bottleneck" not in {f["id"] for f in done["findings"]}
    assert len(client.get("/api/state", headers=h("b")).json()["findings"]) == 5
    assert [a["action"] for a in done["audit"]][-2:] == ["approve", "apply (simulated)"]


def test_api_oversized_blocked_and_health():
    client.post("/api/analyze", headers=h("c"))
    body = {"pool": "chromium-linux", "field": "slots_per_worker", "to": "4"}
    r = client.post("/api/propose", json=body, headers=h("c")).json()
    ch = r["changes"][-1]
    assert ch["blast"]["ok"] is False
    assert client.post(f"/api/changes/{ch['id']}/approve", headers=h("c")).status_code == 409
    assert client.post("/api/changes/Z9/approve", headers=h("d")).status_code == 404
    assert client.get("/health").json()["status"] == "ok"
    assert "test-farm-orchestrator" in client.get("/").text


def test_eval_gate_passes():
    r = evalrun.run()
    assert evalrun.check(r) == []
    assert (r["failures_before"], r["failures_after"]) == (118, 32)


def test_report_offline_is_grounded(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    out = report.draft(seed_pools())
    assert out["source"]["kind"] == "deterministic"
    ok, why = report.grounded(out["prose"], out["grounding_prompt"], seed_pools(), ALL_TESTS)
    assert ok, why


@pytest.mark.parametrize("text,frag", [
    ("Rolling back chromium-linux fixes 4242 failures, which is great for everyone here.", "4242"),
    ("C9 is the best change because it lowers the wait on the slowest pool a lot, trust me.", "C9"),
    ("Move upload_video_v2 onto the pool and the wait on chromium-linux drops a lot overall.",
     "upload_video_v2"),
    ("too short", "short"),
])
def test_grounding_rejects(text, frag):
    prompt = "chromium-linux upload_video C1 C2 50 runs"
    ok, why = report.grounded(text, prompt, seed_pools(), ALL_TESTS)
    assert not ok and frag in why


def test_model_answer_used_when_grounded(monkeypatch):
    from farm import llm
    pools = seed_pools()
    prompt = report.prompt_text(report.facts(pools))
    text = ("The flaky tests fail on chromium-124 and at high slot density, not randomly. "
            "ios-sim is short of capacity.\n- C1: Raise ios-sim to 24 workers, it misses its SLO\n"
            "- C4: Roll chromium-linux back from chromium-124 to chromium-123, 50 runs fail")
    ok, why = report.grounded(text, prompt, pools, ALL_TESTS)
    assert ok, why
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "complete", lambda *a, **k: llm.Completion(text, "fallback",
                        "small CPU model, answers may be weaker", "qwen"))
    out = report.draft(pools)
    assert out["source"]["kind"] == "llm" and out["prose"] == text
    assert "small CPU model" in out["source"]["label"]


def test_llm_retries_when_gateway_busy(monkeypatch):
    import io
    import json
    import urllib.error

    from farm import llm
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    calls = []
    busy = json.dumps({"error": {"retryable": True, "retry_after": 1}}).encode()

    class Resp(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def fake(req, timeout=0):
        calls.append(1)
        if len(calls) < 3:
            raise urllib.error.HTTPError("http://x", 429, "busy", {}, io.BytesIO(busy))
        return Resp(json.dumps({"x_tier": "fallback", "x_label": "cpu", "model": "q",
                                "choices": [{"message": {"content": " hi "}}]}).encode())

    monkeypatch.setattr(llm.urllib.request, "urlopen", fake)
    got = llm.complete("s", "p")
    assert got and got.text == "hi" and len(calls) == 3


def test_llm_gives_up_on_non_retryable(monkeypatch):
    import io
    import urllib.error

    from farm import llm
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")

    def fake(req, timeout=0):
        raise urllib.error.HTTPError("http://x", 429, "limit", {}, io.BytesIO(
            b'{"error":{"limit":"daily","retryable":false}}'))

    monkeypatch.setattr(llm.urllib.request, "urlopen", fake)
    assert llm.complete("s", "p") is None


def test_ranking_is_code_decided_and_bullets_collapsed(monkeypatch):
    from farm import llm
    pools = seed_pools()
    ranked = [c.id for c in report.ranked_changes(report.facts(pools)["changes"])]
    assert ranked == ["C1", "C4", "C5", "C2", "C3"]
    text = ("Both clusters sit on one image and one slot density, so the farm causes them.\n"
            "- - C1: raises ios-sim capacity to meet its wait target\n"
            "- - C4: rolls back chromium-124 where 50 runs failed")
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "complete", lambda *a, **k: llm.Completion(text, "free", "", "m"))
    out = report.draft(pools)
    assert out["source"]["kind"] == "llm" and "- - " not in out["prose"]
