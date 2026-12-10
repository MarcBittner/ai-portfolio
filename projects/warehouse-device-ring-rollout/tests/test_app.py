import json

from fastapi.testclient import TestClient

from wdrollout import domain, evaluate, llm
from wdrollout.api import app

client = TestClient(app)


def test_bad_port_stops_at_one_warehouse_and_spares_the_rest():
    r = domain.rollout("port-move")
    assert [x["status"] for x in r["rings"]] == ["healthy", "rolled back", "not started"]
    assert r["summary"]["devices_never_touched"] == 24
    assert r["summary"]["running"] == domain.PREVIOUS


def test_full_path_diagnose_then_approve_fix():
    for release in ("port-move", "new-endpoint", "big-image"):
        run = client.post("/api/rollout", json={"release": release}).json()
        assert client.post(f"/api/approve/{run['id']}").status_code == 409
        d = client.post(f"/api/diagnose/{run['id']}", json={"use_model": False}).json()
        assert all(c["ok"] for c in d["checks"]) and d["fix"]
        after = client.post(f"/api/approve/{run['id']}").json()
        assert not after["halted"]


def test_good_release_has_nothing_to_diagnose():
    run = client.post("/api/rollout", json={"release": "good"}).json()
    assert not run["halted"]
    assert client.post(f"/api/diagnose/{run['id']}", json={"use_model": False}).status_code == 409


def test_unknown_release_is_422():
    assert client.post("/api/rollout", json={"release": "nope"}).status_code == 422


def test_wrong_model_answer_is_rejected(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: {"text": json.dumps({"cause": "disk_full", "devices": ["reno-01"]}), "tier": "t", "label": "fake"})
    d = llm.diagnose("port-move", domain.rollout("port-move")["failed"], True)
    assert d["source"] == "rules" and d["rejected"] and d["cause"] == "firewall_blocked"


def test_right_model_answer_is_kept(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: {"text": json.dumps({"cause": "firewall_blocked", "devices": ["reno-01"]}), "tier": "t", "label": "fake"})
    d = llm.diagnose("port-move", domain.rollout("port-move")["failed"], True)
    assert d["source"] == "model" and d["devices"] == ["reno-01"]


def test_evaluation_passes():
    report = evaluate.run()
    assert report["ok"], [r for r in report["rows"] if not r["pass"]]


def test_stray_trailing_brace_is_tolerated():
    assert llm.json_obj('{"cause": "disk_full"}}') == {"cause": "disk_full"}
