import os
import tempfile

os.environ["READINESS_DB"] = os.path.join(tempfile.mkdtemp(), "t.db")
os.environ.pop("LLM_GATEWAY_URL", None)

import pytest
from fastapi.testclient import TestClient

from readiness import brief
from readiness.app import app

client = TestClient(app)
REASON = "Track failures reproduce at real latency"


@pytest.fixture(autouse=True)
def fresh():
    client.post("/api/reset")


def look(sid):
    return client.get(f"/api/scenarios/{sid}/investigation").json()


@pytest.mark.parametrize("sid,suggested,words", [
    ("S01", "fail", "Simulation setup is wrong"),
    ("S02", "inconclusive", "map version"),
    ("S03", "inconclusive", "pass rule"),
    ("S04", "fail", "Software behaviour"),
    ("S05", "inconclusive", "scope was not met"),
    ("S06", "pass", "passed"),
])
def test_investigation_separates_setup_from_software(sid, suggested, words):
    found = look(sid)
    assert found["suggested"] == suggested
    assert words in found["cause"]


def test_scope_gaps_and_regression_are_flagged():
    rows = {s["id"]: s for s in client.get("/api/state").json()["scenarios"]}
    assert len(rows["S05"]["gaps"]) == 2 and rows["S08"]["gaps"] == ["Closed course: 12 of 20 planned runs"]
    assert rows["S04"]["regressed"] and not rows["S06"]["regressed"]


def test_pass_is_refused_when_evidence_does_not_support_it():
    res = client.post("/api/scenarios/S01/outcome", json={"outcome": "pass", "reason": REASON})
    assert res.status_code == 409 and "Cannot report a pass" in res.json()["detail"]
    assert client.post("/api/scenarios/S01/outcome", json={"outcome": "fail", "reason": "short"}).status_code == 409
    assert client.post("/api/scenarios/S99/outcome", json={"outcome": "fail", "reason": REASON}).status_code == 404


def test_risks_rank_and_mitigation_restricts_the_domain():
    state = client.post("/api/scenarios/S01/outcome", json={"outcome": "fail", "reason": REASON}).json()
    assert [r["id"] for r in state["risks"]][:2] == ["S01", "S04"]
    state = client.post("/api/risks/S01/mitigation", json={"action": "restrict_odd"}).json()
    assert next(c for c in state["odd"] if c["scenario"] == "S01")["status"] == "Restrict"
    state = client.post("/api/risks/S04/mitigation", json={"action": "software_fix", "note": "Earlier yield"}).json()
    assert state["roadmap"][0]["team"] == "Prediction"
    assert client.post("/api/risks/S06/mitigation", json={"action": "restrict_odd"}).status_code == 409


def test_readout_falls_back_and_rejects_bad_model_text():
    assert client.post("/api/readout").json()["source"] == "Fixed template (no model)"
    state = client.get("/api/state").json()
    for text, why in [("All fine.", "left out"), ("S01 S02 S04: the build is safe.", "safe or ready"),
                      ("S01 S02 S04 failed 77 times.", "number")]:
        got = brief.write(state["risks"], state["odd"], chat=lambda *a, t=text: (t, "m"))
        assert why in got["checked"]
    good = brief.write(state["risks"], state["odd"], chat=lambda *a: ("S01, S02 and S04 are open.", "m"))
    assert good["source"] == "m"
