from fastapi.testclient import TestClient

from buildpipe.api import app
from buildpipe.catalog import CAUSES
from buildpipe.pipeline import Pipeline, classify
from buildpipe.schedule import plan

client = TestClient(app)


def test_every_sample_log_is_classified_as_its_own_cause():
    for key, cause in CAUSES.items():
        for platform in cause["platforms"]:
            assert classify(cause["log"].format(platform=platform)) == key
    assert classify("link: unresolved external symbol") is None


def test_a_check_stops_the_fault_before_the_full_build():
    p = Pipeline()
    late = p.submit("Ember Vault", ["PS5"], "sdk")[0]
    p.guards.add("sdk")
    early = p.submit("Ember Vault", ["PS5"], "sdk")[0]
    assert late.status == early.status == "failed"
    assert late.stages[-1]["name"] == "Package" and early.stages[-1]["name"] == "Validate"
    assert early.minutes == 4 < late.minutes
    assert "check_sdk_pin" in p.jenkinsfile() and "In the pipeline now." in p.postmortem("sdk")


def test_history_ranks_causes_by_hours_lost():
    rows = Pipeline().failures()
    assert rows[0]["key"] == "sdk"
    assert [r["hours_lost"] for r in rows] == sorted((r["hours_lost"] for r in rows), reverse=True)


def test_only_a_passing_build_can_be_sent_to_a_partner():
    client.post("/api/reset")
    good = client.post("/api/changes", json={"title": "Harbor Rally", "platforms": ["iOS"]}).json()["builds"][0]
    sent = client.post(f"/api/builds/{good['id']}/send", json={"site": "QA partner (India)"})
    assert sent.json()["sent_to"] == ["QA partner (India)"]
    bad = client.post("/api/changes", json={"title": "Harbor Rally", "platforms": ["iOS"], "fault": "sign"}).json()
    res = client.post(f"/api/builds/{bad['builds'][0]['id']}/send", json={"site": "Home studio"})
    assert res.status_code == 409


def test_a_fault_that_cannot_happen_on_the_platform_is_refused():
    res = client.post("/api/changes", json={"title": "Ember Vault", "platforms": ["Windows"], "fault": "sdk"})
    assert res.status_code == 422 and "PS5" in res.json()["detail"]
    assert client.post("/api/changes", json={"title": "Ember Vault", "platforms": []}).status_code == 422


def test_night_plan_misses_today_and_makes_it_with_cache_and_incremental():
    today = plan(4, 1, False, False)
    better = plan(4, 1, True, True)
    assert not today["on_time"] and better["on_time"]
    assert better["agent_hours"] < today["agent_hours"]
    by_agent: dict[str, int] = {}
    for job in better["jobs"]:
        assert job["start"] >= by_agent.get(job["agent"], 0)
        by_agent[job["agent"]] = job["start"] + job["minutes"]


def test_pages_and_health():
    assert client.get("/health").status_code == 200
    assert "Game build pipeline desk" in client.get("/").text
