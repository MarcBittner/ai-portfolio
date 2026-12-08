from fastapi.testclient import TestClient

from scraper_agent import api, target
from scraper_agent.agent import direct_fetcher

api.http_fetcher = direct_fetcher
client = TestClient(api.app)


def drive(goal, variant, session="t1"):
    rid = client.post("/api/runs", json={"session": session, "goal": goal, "variant": variant}).json()["id"]
    events = []
    while True:
        r = client.post(f"/api/runs/{rid}/step").json()
        if r.get("done") or r.get("paused"):
            return rid, events
        events.append(r["event"])
        if r["event"]["kind"] == "result":
            return rid, events


def test_health_index_meta():
    assert client.get("/health").json()["status"] == "ok"
    assert "Self-healing" in client.get("/").text
    assert set(client.get("/api/meta").json()["goals"]) == set(target.GOALS)


def test_target_page_challenge_over_http():
    assert 'data-challenge="1"' in client.get("/target/filings/base", headers={"user-agent": "x"}).text
    ok = client.get("/target/filings/base", headers={"user-agent": "Mozilla/5.0 test"}).text
    assert 'data-challenge="1"' not in ok and "Regulatory filings" in ok
    assert client.get("/target/nope/base").status_code == 404


def test_run_heal_and_memory():
    _, ev = drive("holdings", "base")
    assert ev[-1]["ok"]
    _, ev = drive("holdings", "renamed")
    assert ev[-1]["repaired"]
    mem = client.get("/api/memory", params={"session": "t1"}).json()
    assert mem["cache"]["holdings"]["version"] == 2 and mem["repairs"]


def test_takeover_pauses_agent_until_resume_or_forced_step():
    rid = client.post("/api/runs", json={"session": "t2", "goal": "earnings", "variant": "base"}).json()["id"]
    assert client.post(f"/api/runs/{rid}/step").json()["event"]["kind"] == "plan"
    client.post(f"/api/runs/{rid}/pause")
    assert client.post(f"/api/runs/{rid}/step").json() == {"paused": True}
    forced = client.post(f"/api/runs/{rid}/step", params={"force": True}).json()
    assert forced["event"]["kind"] == "fetch"
    client.post(f"/api/runs/{rid}/resume")
    assert client.post(f"/api/runs/{rid}/step").json()["event"]["kind"] == "perceive"


def test_human_edit_is_validated_and_saved():
    drive("earnings", "base", "t3")
    spec = client.get("/api/memory", params={"session": "t3"}).json()["cache"]["earnings"]["spec"]
    import json
    edited = json.loads(spec)
    edited["fields"]["eps_est"] = "td.c-eps_est"
    rid = client.post("/api/runs", json={"session": "t3", "goal": "earnings", "variant": "base"}).json()["id"]
    assert client.post(f"/api/runs/{rid}/override", json={"spec": edited}).json()["queued"]
    rid, ev = drive("earnings", "base", "t3")
    assert any(e["kind"] == "human" for e in ev) and ev[-1]["ok"]


def test_reset_and_eval_endpoint():
    drive("holdings", "base", "t4")
    client.post("/api/reset", params={"session": "t4"})
    assert client.get("/api/memory", params={"session": "t4"}).json()["cache"] == {}
    assert client.get("/api/eval").json()["summary"]["gate"]
