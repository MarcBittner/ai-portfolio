from fastapi.testclient import TestClient

from tokenreplay import detections, engine, evaluate, gateway, triage
from tokenreplay.api import app

client = TestClient(app)


def test_every_detection_passes_its_own_tests_and_states_its_misses():
    assert all(t["pass"] for t in engine.run_tests())
    assert all(d.COVERS and d.MISSES and d.TESTS for d in detections.ALL)


def test_untuned_rules_catch_every_attack_and_are_noisy():
    r = engine.replay()
    assert r["missed"] == [] and r["false_alerts"] > 0


def test_gate_blocks_tuning_that_loses_a_true_positive():
    assert engine.gate("vpn-managed")["merge"]
    for bad in ("mfa-passed", "hosting-only"):
        g = engine.gate(bad)
        assert not g["merge"] and g["after"]["missed"]


def test_merged_tunings_remove_all_noise_and_keep_all_attacks():
    r = engine.replay(["vpn-managed", "mobile-managed"])
    assert r["false_alerts"] == 0 and r["missed"] == []


def test_missing_log_source_is_reported_as_blind():
    r = engine.replay(offline=["cloud"])
    assert r["blind"] and r["missed"]


def test_revoke_needs_approval_and_stops_the_token():
    body = {"visitor": "t1", "session": "s-7f3a"}
    assert client.post("/api/attacker", json=body).json()["status"] == 200
    done = client.post("/api/revoke", json=body).json()["done"]
    assert done == ["revoke-session", "disable-key:key-9Q2", "rotate-secret:prod/DEPLOY_TOKEN"]
    assert client.post("/api/attacker", json=body).json()["status"] == 401
    assert client.post("/api/attacker", json={**body, "visitor": "t2"}).json()["status"] == 200


def test_benign_session_cannot_be_revoked_and_bad_merge_is_refused():
    assert client.post("/api/revoke", json={"visitor": "t3", "session": "s-1111"}).status_code == 409
    assert client.post("/api/merge", json={"visitor": "t3", "change": "mfa-passed"}).status_code == 409
    assert client.post("/api/merge", json={"visitor": "t3", "change": "vpn-managed"}).status_code == 200


def test_model_note_that_downgrades_the_verdict_is_rejected(monkeypatch):
    monkeypatch.setattr(gateway, "available", lambda: True)
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: {"text": '{"verdict":"benign network change","cite":["e99"],"actions":[]}', "tier": "t", "label": "m"})
    r = triage.triage("s-7f3a")
    assert r["source"] == "rules" and r["rejected"]["failed"]
    assert all(c["ok"] for c in r["checks"])


def test_eval_and_pages():
    assert all(s["n"] == s["pass"] for s in evaluate.run()["summary"].values())
    assert client.get("/health").json()["ok"] is True
    assert client.get("/").status_code == 200
    assert client.get("/api/meta").json()["detections"]
