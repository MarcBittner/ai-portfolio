import pytest
from fastapi.testclient import TestClient

from fleet import engine, provision
from fleet.api import app

client = TestClient(app)


def test_health_and_index():
    assert client.get("/health").json()["status"] == "ok"
    assert "cross-repo-agent-fleet" in client.get("/").text


def test_reviewers_catch_three_seeded_defects_then_merge():
    r = engine.execute()
    assert r["status"] == "merged"
    first = r["rounds"][0]["findings"]
    assert {f["reviewer"] for f in first} == {"tenant-isolation", "rollout", "contract"}
    assert r["rounds"][-1]["findings"] == []
    assert all(g["ok"] for g in r["gates"])
    assert len(r["reconcile"]["main"]["api"]) >= 3


def test_agents_ran_in_parallel_worktrees():
    r = engine.execute()
    firsts = [t["attempts"][0] for t in r["tasks"].values()]
    assert len({t["branch"] for t in r["tasks"].values()}) == 4
    assert max(a["start_ms"] for a in firsts) < min(a["end_ms"] for a in firsts)


def test_without_review_the_gates_hold_main():
    r = engine.execute(review=False)
    assert r["status"] == "held"
    bad = [g["gate"] for g in r["gates"] if not g["ok"]]
    assert any("tenant a cannot find tenant b" in g for g in bad)
    assert "main" not in r["reconcile"]


def test_overlap_refused_before_any_agent_starts():
    r = engine.execute(plan="overlapping")
    assert r["status"] == "refused" and r["tasks"] == {}
    assert r["reconcile"]["overlaps"][0]["files"] == ["orders_sdk/models.py"]


def test_forced_overlap_stops_at_a_real_git_conflict():
    r = engine.execute(plan="overlapping", force=True)
    assert r["status"] == "conflict"
    c = r["reconcile"]["conflicts"][0]
    assert c["files"] == ["orders_sdk/models.py"] and "<<<<<<<" in c["markers"]


def test_clean_agents_need_no_rework():
    r = engine.execute(seed_defects=False)
    assert r["status"] == "merged" and len(r["rounds"]) == 1


@pytest.mark.parametrize(
    ("fault", "unproven"),
    [("none", []), ("dropped_row", ["migrate", "traceability"]), ("leaky_scope", ["isolation"])],
)
def test_environment_proofs(fault, unproven):
    r = provision.provision(fault)
    assert [s["step"] for s in r["steps"] if not s["proven"]] == unproven
    assert (r["status"] == "live") == (not unproven)


def test_api_validation():
    assert client.post("/api/fleet/runs", json={"plan": "nope"}).status_code == 422
    assert client.post("/api/environments", json={"fault": "nope"}).status_code == 422
    rec = client.post("/api/fleet/runs", json={}).json()
    assert client.get(f"/api/fleet/runs/{rec['id']}").json()["status"] == "merged"
    assert client.get("/api/fleet/runs/999999").status_code == 404
