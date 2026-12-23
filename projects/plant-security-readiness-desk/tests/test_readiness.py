import pytest
from fastapi.testclient import TestClient

from plantsec.api import app
from plantsec.data import CONTROLS, FLOWS, ZONES
from plantsec.rules import check, fix

client = TestClient(app)


def assess(**state):
    res = client.post("/api/assess", json=state)
    assert res.status_code == 200, res.text
    return res.json()


def flow(src, dst, how="network", controls=()):
    return {"src": src, "dst": dst, "how": how, "controls": list(controls)}


def test_network_link_to_restricted_enclave_breaks_even_with_every_control():
    assert check(flow("eng", "restricted", controls=CONTROLS))


def test_nothing_connects_into_safety_systems():
    bad = flow("corp", "safety", controls=CONTROLS)
    assert check(bad) and fix(bad) is None


@pytest.mark.parametrize("how", ["network", "media"])
def test_every_fix_meets_the_standard(how):
    for src in ZONES:
        for dst in ZONES:
            if src != dst:
                fixed = fix(flow(src, dst, how))
                assert fixed is None or check(fixed) == [], (src, dst)


def test_sample_plant_has_findings_and_milestones_at_risk():
    data = assess()
    assert {f["id"] for f in data["flows"] if f["findings"]} == {"f1", "f2", "f3", "f7", "f8"}
    assert [m["status"] for m in data["milestones"]] == ["at risk"] * 3
    assert "Decisions needed" in data["brief"]


def test_fixes_evidence_and_staffing_clear_the_plant():
    first = assess()
    ids = [f[0] for f in FLOWS]
    received = [b["id"] for m in first["milestones"] for b in m["blockers"] if b["kind"] == "evidence"]
    done = assess(fixed=ids, received=received)
    assert [m["status"] for m in done["milestones"]] == ["ready"] * 3
    assert "No decision needed" in done["brief"]
    staffed = assess(team={r: 3 for r in ["ot", "iam", "detect", "grc", "arch"]})
    assert [m["status"] for m in staffed["milestones"]] == ["on plan"] * 3


def test_proposed_connection_is_reviewed():
    data = assess(proposed=[{"name": "x", "src": "internet", "dst": "ot", "how": "network"}])
    assert data["flows"][-1]["id"] == "p1" and data["flows"][-1]["findings"]


def test_bad_proposals_are_rejected():
    for bad in [{"src": "corp", "dst": "corp"}, {"src": "corp", "dst": "nowhere"}]:
        res = client.post("/api/assess", json={"proposed": [{"name": "x", "how": "network", **bad}]})
        assert res.status_code == 422


def test_pages():
    assert client.get("/health").json() == {"ok": True}
    assert "Plant security readiness desk" in client.get("/").text
