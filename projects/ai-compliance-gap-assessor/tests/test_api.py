import pytest
from fastapi.testclient import TestClient

from gap import api, gateway
from gap.engine import SCENARIOS


@pytest.fixture()
def client():
    api.AUDIT.clear()
    return TestClient(api.app)


def _assess(client, i=0):
    return client.post("/api/assess", json={"text": SCENARIOS[i]["text"]}).json()


def test_health_and_page(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "AI compliance gap assessor" in client.get("/").text


def test_assess_rejects_short_text(client):
    assert client.post("/api/assess", json={"text": "hi"}).status_code == 422


def test_memo_locked_until_every_gap_is_decided(client):
    a = _assess(client, 2)
    assert a["undecided"]
    assert client.get(f"/api/assess/{a['id']}/memo").status_code == 409
    for cid in a["undecided"]:
        r = client.post(f"/api/assess/{a['id']}/decide", json={"control": cid, "action": "accept", "reviewer": "QA"})
        assert r.status_code == 200
    memo = client.get(f"/api/assess/{a['id']}/memo")
    assert memo.status_code == 200 and "Decision: accept by QA" in memo.text
    assert len(client.get("/api/audit").json()) == len(a["undecided"])


def test_edit_needs_text_and_unknown_control_404(client):
    a = _assess(client)
    cid = a["undecided"][0]
    assert client.post(f"/api/assess/{a['id']}/decide", json={"control": cid, "action": "edit"}).status_code == 422
    assert client.post(f"/api/assess/{a['id']}/decide", json={"control": "C99", "action": "accept"}).status_code == 404


def test_reject_is_recorded_with_reason(client):
    a = _assess(client)
    cid = a["undecided"][0]
    r = client.post(f"/api/assess/{a['id']}/decide", json={"control": cid, "action": "reject", "text": "out of scope"}).json()
    assert r["decisions"][cid]["text"] == "Finding rejected: out of scope"


def test_draft_without_gateway_keeps_standard_text(client, monkeypatch):
    monkeypatch.setattr(gateway, "URL", "")
    a = _assess(client)
    cid = a["undecided"][0]
    job = client.post(f"/api/assess/{a['id']}/draft/{cid}").json()["job"]
    for _ in range(200):
        j = client.get(f"/api/job/{job}").json()
        if j["state"] == "done":
            break
    assert j["ok"] is False and "standard remediation text" in j["note"]


def test_model_draft_is_checked_and_labelled(client, monkeypatch):
    a = _assess(client)
    cid = "C20"
    f = next(x for x in a["findings"] if x["control"] == cid)
    good = {"text": f"Legal will file the provider terms within {f['due_days']} days [{cid}].", "tier": "fallback", "label": "CPU model", "model": "m", "ms": 5}
    monkeypatch.setattr(gateway, "chat", lambda *a_, **k: good)
    res = api._model_draft(a, f, "v")
    assert res["ok"] and res["model"]["tier"] == "fallback"
    monkeypatch.setattr(gateway, "chat", lambda *a_, **k: good | {"text": "Invented 77 days [C20]"})
    assert api._model_draft(a, f, "v")["ok"] is False
    monkeypatch.setattr(gateway, "chat", lambda *a_, **k: good | {"tier": "offline"})
    assert "offline tier" in api._model_draft(a, f, "v")["note"]


def test_eval_gate_passes(client):
    e = client.get("/api/eval").json()
    assert e["gate"]["pass"] and e["by_split"]["holdout"]["n"] == 6
