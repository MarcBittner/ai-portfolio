import pytest
from fastapi.testclient import TestClient

from platformdesk.api import app

c = TestClient(app)


def test_health_and_page():
    assert c.get("/health").json()["ok"] is True
    assert "platform-team-operating-model-desk" in c.get("/").text


def test_registry_breaches_budget_and_pages():
    s = {x["tool"]: x for x in c.get("/api/slos").json()}
    r = s["artifact-registry"]
    assert r["budget_remaining_pct"] < 0 and r["alert"] == "page" and r["policy"].startswith("freeze")
    assert s["source-control"]["alert"] == "ok" and s["dev-portal"]["policy"].startswith("slow")


def test_estate_consistent():
    e = c.get("/api/estate").json()
    assert e["teams"] == 48 == sum(b["teams"] for b in e["by_bu"])


def test_roadmap_gates_waves_on_budget():
    w = c.get("/api/roadmap").json()
    assert [x["wave"] for x in w] == [1, 2, 3, 4] and "25%" in w[1]["gate"]


def test_incident_and_postmortem():
    i = c.get("/api/incidents/registry-storage-latency").json()
    assert i["slo"]["tool"] == "artifact-registry" and len(i["timeline"]) == 6
    md = c.get("/api/incidents/registry-storage-latency/postmortem").json()["markdown"]
    assert "Follow-up actions" in md and "Blameless" in md


@pytest.mark.parametrize("path", ["/api/incidents/nope", "/api/incidents/nope/postmortem"])
def test_unknown_incident_404(path):
    assert c.get(path).status_code == 404


def test_capacity_follows_error_budget():
    m = c.get("/api/operating-model").json()
    sq = {s["tool"]: s for s in m["squads"]}
    assert sq["artifact-registry"]["feature_pct"] == 10 and sq["artifact-registry"]["on_call"].startswith("1 of")
    assert sq["source-control"]["feature_pct"] == 70
    assert m["engineers"] == 14 == round(m["feature_engineers"] + m["reliability_engineers"])
    assert {a["standard"] for a in m["standards_adoption"]} >= {"Golden pipeline", "Central registry"}
