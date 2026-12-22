import pytest
from fastapi.testclient import TestClient

from desk.api import app
from desk.design import design, transfer_hours
from desk.poc import Namespace, run_poc
from desk.qualify import qualify
from desk.samples import SAMPLES
from desk.signoff import signoff

client = TestClient(app)


def test_health_and_page():
    assert client.get("/health").json() == {"status": "ok"}
    assert "Hybrid cloud storage presales desk" in client.get("/").text


def test_incomplete_discovery_blocks_design_and_signoff():
    d = SAMPLES["retail"]
    assert qualify(d)["stage"] == "discovery incomplete"
    assert client.post("/api/design", json=d.model_dump()).status_code == 409
    assert client.post("/api/poc", json=d.model_dump()).status_code == 409
    r = signoff(d, [])
    assert not r["signed"] and "discovery: hot_pct unknown" in r["blockers"]


@pytest.mark.parametrize("key", ["studio", "hospital", "biotech"])
def test_signoff_needs_every_open_check_accepted(key):
    d = SAMPLES[key]
    assert not signoff(d, [])["signed"]
    accepted = [c["name"] for c in run_poc(d)["checks"] if c["status"] in ("open", "condition")]
    r = signoff(d, accepted)
    assert r["signed"], r["blockers"]
    assert "architecture signed off" in r["brief"] and "POC results" in r["brief"]


def test_failed_check_cannot_be_accepted_away():
    d = SAMPLES["studio"].model_copy(update={"link_gbps": 0.1})
    checks = run_poc(d)["checks"]
    r = signoff(d, [c["name"] for c in checks])
    assert not r["signed"] and "failed: Replication meets RPO" in r["blockers"]


def test_transfer_time_and_growth():
    assert transfer_hours(1, 1, efficiency=1) == pytest.approx(2.222, abs=0.001)
    assert design(SAMPLES["studio"])["capacity_tb"]["year3"] == round(800 * 1.35**3)


def test_recommendation_never_has_a_known_limit():
    for key in ("studio", "hospital", "biotech"):
        s = design(SAMPLES[key])
        assert not next(o for o in s["options"] if o["id"] == s["recommended"])["fits"]


def test_snapshot_is_immutable():
    ns = Namespace()
    ns.write_file("/share/a", b"x")
    ns.snapshot("s")
    with pytest.raises(PermissionError):
        ns.snapshot("s")


def test_bad_input_rejected():
    body = SAMPLES["studio"].model_dump() | {"capacity_tb": -1}
    assert client.post("/api/qualify", json=body).status_code == 422
