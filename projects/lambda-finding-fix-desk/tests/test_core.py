import pytest
from fastapi.testclient import TestClient

from findfix import api, data, engine, gateway, guard

client = TestClient(api.app)


@pytest.mark.parametrize("f", data.FINDINGS, ids=lambda f: f["id"])
def test_fix_is_verified_by_replay(f):
    r = engine.replay(f)
    assert r["before"]["attack_worked"] and r["before"]["legit_works"]
    assert not r["after"]["attack_worked"] and r["after"]["legit_works"]
    assert r["verified"]


def test_context_outranks_scanner_severity():
    q = engine.queue()
    assert q[-1]["scanner"] == "critical" and q[-1]["priority"] == "P3"
    assert q[0]["priority"] == "P1"
    assert all(sum(p[0] for p in i["parts"]) == i["score"] for i in q)


def test_required_check_on_new_code():
    assert [h["rule"] for h in guard.check(data.CHECK_SAMPLE)] == ["sql-string-building", "whole-event-logged"]
    assert guard.check("def handler(event, cloud):\n    print(event['requestContext'])\n") == []
    assert client.post("/api/check", json={"code": "def ("}).status_code == 422


def test_note_guard():
    f = engine.find("F-01")
    assert engine.check_note(engine.template_note(f), f) == ""
    assert "does not name" in engine.check_note("Please fix it.", f)
    assert "number" in engine.check_note("get_receipt leaks 5000 records.", f)
    assert "nothing left" in engine.check_note("get_receipt has been fixed.", f)


@pytest.mark.parametrize("tier,text,written_by", [("fallback", "get_receipt returns any receipt; check the owner.", "model (fallback tier)"),
                                                   ("fallback", "All good.", "template"), ("offline", "x", "template")])
def test_note_route(monkeypatch, tier, text, written_by):
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: {"text": text, "tier": tier, "label": "", "model": "m", "ms": 1})
    assert client.post("/api/note/F-01", json={}).json()["written_by"] == written_by


def test_pages():
    assert client.get("/health").json()["findings"] == 6
    assert "Lambda finding fix desk" in client.get("/").text
    assert client.get("/api/queue").json()["reports"] == 8
    assert client.get("/api/finding/F-01").json()["code"]["before"].startswith("def get_receipt")
    assert client.get("/api/finding/nope").status_code == 404
