from fastapi.testclient import TestClient

from fleetmig.api import app

c = TestClient(app)


def test_health_and_index():
    assert c.get("/health").json()["status"] == "ok"
    assert "Endpoint fleet migration planner" in c.get("/").text


def test_population_and_device():
    p = c.get("/api/population").json()
    assert p["cohorts"] and p["expected_devices"] == 240
    rows = c.get("/api/devices", params={"cause": "tls_inspection"}).json()
    d = c.get(f"/api/device/{rows[0]['id']}").json()
    assert d["diagnosis"]["cause"] == "tls_inspection" and "truth" not in d["device"]
    assert c.get("/api/device/nope").status_code == 404


def test_explain_offline_template():
    rows = c.get("/api/devices", params={"cause": "agent_stopped"}).json()
    o = c.post(f"/api/device/{rows[0]['id']}/explain").json()
    assert o["tier"] == "offline" and o["grounded"] and o["opinion"]["status"] == "offline"


def test_draft_all_platforms_is_blocked_with_split():
    r = c.post("/api/draft", json={"request": "disk encryption off", "platform": "all"}).json()
    assert not r["lint"]["ok"] and r["dry_run"] is None
    assert [s["lint"] for s in r["split"]] == [True, True, True]


def test_draft_macos_dry_run():
    r = c.post("/api/draft", json={"request": "disk encryption off", "platform": "macos"}).json()
    assert r["lint"]["ok"] and r["dry_run"]["by_os"]["macos"]["pass"] > 0


def test_lint_and_dryrun_endpoints():
    assert not c.post("/api/lint", json={"query": "DROP TABLE x"}).json()["ok"]
    r = c.post("/api/dryrun", json={"query": "SELECT 1 FROM os_version", "platforms": ["linux"]}).json()
    assert r["dry_run"]["total"]["pass"] > 0


def test_rollout_gate_endpoint():
    assert c.post("/api/rollout/gate", json={"wave": 2}).json()["verdict"] == "PAUSE"
    assert c.post("/api/rollout/gate", json={"wave": 2, "apply_fixes": True}).json()["verdict"] == "PAUSE"
    assert c.post("/api/rollout/gate", json={"wave": 5}).status_code == 422
    assert len(c.get("/api/rollout").json()["sequence"]) == 4


def test_misc_endpoints():
    assert c.get("/api/coexistence").json()["conflicts"] == 2
    assert c.get("/api/config").json()["drift"]["items"]
    assert all(c.get("/api/eval").json()["gate"].values())
    assert c.post("/api/lint", content="x" * 30000, headers={"content-type": "application/json"}).status_code == 413


def test_model_query_with_inverted_logic_is_flagged(monkeypatch):
    from fleetmig import llm
    from tests_helpers import use_reply  # noqa: I001
    use_reply(monkeypatch, llm, "SELECT 1 FROM disk_encryption WHERE encrypted = 0;")
    r = c.post("/api/draft", json={"request": "disk encryption off", "platform": "macos"}).json()
    assert r["source"] == "model" and r["suspect"] is True and r["reference"]["pass_pct"] > 90
