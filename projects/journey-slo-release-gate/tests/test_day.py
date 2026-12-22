import json
from pathlib import Path

from fastapi.testclient import TestClient

from journeygate import __main__, api, exports, spec, telemetry

EXAMPLE = "ci/evidence.example.json"


def client() -> TestClient:
    return TestClient(api.app)


def test_quiet_day_does_not_page():
    assert telemetry.alerts(telemetry.history(), spec.load()) == []


def test_single_spike_does_not_page():
    buckets = telemetry.history()
    buckets.append(telemetry.Bucket(1200, {"sign_in": 60}, 0))
    assert telemetry.alerts(buckets, spec.load()) == []


def test_gate_block_promote_page_rollback_review():
    c = client()
    c.get("/api/day")
    slow = c.post("/api/builds/4.12.0/gate").json()["candidates"][0]["gate"]
    assert [k["ok"] for k in slow["checks"]] == [True, False, True, True]
    assert c.post("/api/builds/4.12.1/promote").status_code == 409
    assert not c.post("/api/builds/4.12.1/gate").json()["candidates"][1]["gate"]["passed"]
    c.post("/api/builds/4.12.1/rehearse")
    assert c.post("/api/builds/4.12.1/gate").json()["candidates"][1]["gate"]["passed"]
    d = c.post("/api/builds/4.12.1/promote").json()
    assert d["alerts"][0]["action"] == "page"
    assert d["incident"]["step"] == "account_summary"
    assert d["servicenow"]["node"] == "accounts-api"
    assert d["servicenow"]["additional_info"]["runbook"].endswith("#account_summary")
    assert c.post("/api/review").status_code == 409
    d = c.post("/api/rollback").json()
    assert not [a for a in d["alerts"] if a["action"] == "page"]
    assert d["incident"]["restored"] - d["incident"]["started"] == 20
    assert d["dora"]["change_failure_rate_percent"] == 20
    d = c.post("/api/review").json()
    assert len(d["review"]["backlog"]) == 3
    assert c.post("/api/reset").json()["incident"] is None


def test_visitors_do_not_share_a_day():
    a, b = client(), client()
    a.get("/api/day")
    b.get("/api/day")
    a.post("/api/builds/4.12.0/gate")
    assert b.get("/api/day").json()["candidates"][0]["gate"] is None


def test_dynatrace_objects_cover_both_stages():
    objects = exports.dynatrace_slos()
    assert len(objects) == 4
    assert {o["value"]["targetSuccess"] for o in objects} == {99.9, 99.0}


def test_pipeline_command_blocks_a_regression(capsys, tmp_path):
    assert __main__.main(["gate", EXAMPLE]) == 1
    good = json.loads(Path(EXAMPLE).read_text())
    good["candidate"]["p95_ms"] = 860
    path = tmp_path / "e.json"
    path.write_text(json.dumps(good))
    assert __main__.main(["gate", str(path)]) == 0
    assert "PASS" in capsys.readouterr().out
