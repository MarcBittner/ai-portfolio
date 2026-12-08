import time
from pathlib import Path

from fastapi.testclient import TestClient

from authz_review.api import app

c = TestClient(app)
INDEX = Path(__file__).resolve().parents[1] / "src" / "authz_review" / "static" / "index.html"


def wait(rid):
    for _ in range(400):
        d = c.get(f"/api/runs/{rid}").json()
        if d["status"] != "running":
            return d
        time.sleep(0.02)
    raise AssertionError("run did not finish")


def test_health_and_index():
    assert c.get("/health").json()["ok"] is True
    assert "Try this" in c.get("/").text


def test_run_roundtrip():
    d = wait(c.post("/api/runs", json={"delay": 0}).json()["id"])
    assert d["status"] == "done" and d["stats"]["verified"] == 12 and d["stats"]["rejected"] == 3
    assert d["stats"]["fixes_proved"] == 12


def test_kill_endpoint():
    rid = c.post("/api/runs", json={"delay": 0.05}).json()["id"]
    time.sleep(0.3)
    c.post(f"/api/runs/{rid}/kill")
    assert wait(rid)["status"] == "killed"


def test_probe_scope():
    assert c.post("/api/probe", json={"namespace": "billing-prod"}).json()["allowed"] is False
    assert c.post("/api/probe", json={"op": "write_relationships"}).json()["allowed"] is False
    assert c.post("/api/probe", json={}).json()["allowed"] is True


def test_replay_endpoint_matches_evidence():
    r = c.get("/api/check", params={"resource": "document:handbook", "permission": "edit", "subject": "user:mallory"})
    assert r.json()["result"] == "ALLOWED"
    assert c.get("/api/check", params={"resource": "bad", "permission": "x", "subject": "user:a"}).status_code == 400


def test_eval_endpoint():
    e = c.get("/api/eval").json()
    assert e["verify"]["precision"] == 1.0 and e["naive"]["decoys_reported"] == 3


def test_explain_and_summary_fall_back_offline(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    d = wait(c.post("/api/runs", json={"delay": 0}).json()["id"])
    out = c.post(f"/api/runs/{d['id']}/findings/{d['findings'][0]['id']}/explain").json()
    assert out["tier"] == "offline" and out["text"]
    assert "12 issues confirmed" in c.post(f"/api/runs/{d['id']}/summary").json()["text"]


def test_summary_rejects_invented_numbers(monkeypatch):
    from authz_review import llm

    monkeypatch.setattr(
        llm,
        "chat",
        lambda s, p, fb, v="", max_tokens=100: {"text": "We found 99 issues.", "tier": "fallback", "label": "x"},
    )
    d = wait(c.post("/api/runs", json={"delay": 0}).json()["id"])
    out = c.post(f"/api/runs/{d['id']}/summary").json()
    assert "99" not in out["text"] and out["tier"] == "offline"


def test_try_this_strip_present():
    html = INDEX.read_text(encoding="utf-8")
    assert html.count('class="tryit-b"') == 3 and 'id="tryit-look"' in html


def test_gateway_busy_is_retried_then_labelled(monkeypatch):
    import io
    import urllib.error

    from authz_review import llm

    calls = []

    def boom(req, timeout=0):
        calls.append(1)
        raise urllib.error.HTTPError("u", 429, "busy", {}, io.BytesIO(b'{"error":{"limit":"busy","retry_after":0}}'))

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr(llm.urllib.request, "urlopen", boom)
    out = llm.chat("s", "p", "template")
    assert len(calls) == 3 and out["tier"] == "offline" and "busy" in out["label"]
