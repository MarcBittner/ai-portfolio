import inspect

from fastapi.testclient import TestClient

from payauthz import data, engine, gateway, guard
from payauthz.api import app
from payauthz.service import handlers_after, handlers_before

client = TestClient(app)


def test_every_seeded_bug_is_reproduced_and_closed():
    for e in data.ENDPOINTS:
        r = engine.replay(e["name"])
        assert r["confirmed"] == e["vulnerable"], e["name"]
        assert r["normal_still_works"], e["name"]
        assert r["before"]["normal"]["allowed"], e["name"]
        if e["vulnerable"]:
            assert r["closed"], e["name"]


def test_no_caller_can_cross_tenants_after_the_fix():
    for e in data.ENDPOINTS:
        if e["name"] != "get_fx_rate":
            assert not engine.call("after", e["name"], "mal", (e["attack"] or e["normal"])[1])["allowed"], e["name"]


def test_keyword_scan_is_worse_than_replay():
    ev = engine.evaluate()
    assert ev["replay"] == {"flagged": 6, "real_bugs_found": 6, "real_bugs": 6, "false_alarms": 0}
    assert ev["keyword_scan"]["real_bugs_found"] < 6
    assert ev["keyword_scan"]["false_alarms"] > 0


def test_diff_is_built_from_the_code_that_runs():
    d = engine.diff()
    assert "+def load(" in d["library"]
    assert '+    return authkit.load(db, "transfers"' in d["handlers"]


def test_check_blocks_old_code_and_passes_new_code():
    for e in data.ENDPOINTS:
        if e["vulnerable"]:
            assert guard.check(inspect.getsource(getattr(handlers_before, e["name"]))), e["name"]
    assert guard.check(inspect.getsource(handlers_after)) == []
    assert guard.check(data.CHECK_SAMPLE)


def test_model_draft_is_checked():
    assert engine.check_description(engine.template_description()) == ""
    assert "number" in engine.check_description("authkit closes 40 attacks")
    assert "name" in engine.check_description("we fixed it")


def test_triage_falls_back_without_a_model(monkeypatch):
    monkeypatch.setattr(gateway, "URL", "")
    d = client.post("/api/triage", json={"text": data.SAMPLE_REPORT}).json()
    assert d["endpoint"] == "get_transfer" and d["chosen_by"] == "keyword match" and d["replay"]["closed"]
    d = client.post("/api/describe", json={}).json()
    assert d["written_by"] == "template"


def test_api():
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/").status_code == 200
    r = client.post("/api/run").json()
    assert (r["confirmed"], r["closed"], r["normal_ok"]) == (6, 6, 8)
    assert client.get("/api/endpoint/get_transfer").json()["code"]["after"]
    assert client.get("/api/endpoint/nope").status_code == 404
    a = client.post("/api/attempt", json={"endpoint": "get_transfer", "caller": "mal"}).json()
    assert a["before"]["allowed"] and not a["after"]["allowed"]
    assert client.post("/api/describe", json={"sample_bad_draft": True}).json()["rejected_draft"]
    assert client.post("/api/check", json={"code": "def ("}).status_code == 422
