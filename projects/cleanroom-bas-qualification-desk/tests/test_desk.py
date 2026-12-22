import pytest
from fastapi.testclient import TestClient

from basdesk.api import app
from basdesk.diagnose import diagnose
from basdesk.plant import FAULTS, Config, simulate
from basdesk.qualify import execute
from basdesk.store import CHANGES, Refused, Store


def test_healthy_plant_raises_no_alarm():
    assert simulate(Config()).alarms == []


@pytest.mark.parametrize("fault", sorted(FAULTS))
def test_each_fault_is_alarmed_and_diagnosed(fault):
    run = simulate(Config(), fault=fault)
    assert run.alarms
    assert diagnose(Config(), run)[0]["cause"] == fault
    assert diagnose(Config(), run)[0]["score"] == 1.0


def test_approved_configuration_passes_every_protocol():
    assert [r["result"] for r in execute(Config())] == ["PASS"] * 5


@pytest.mark.parametrize("change", ["aggressive", "no_interlock", "wide_alarm"])
def test_bad_change_cannot_be_released(change):
    store = Store()
    store.propose(change)
    store.qualify()
    assert any(r["result"] == "FAIL" for r in store.results)
    with pytest.raises(Refused):
        store.release()


def test_release_needs_results_for_the_changed_configuration():
    store = Store()
    store.qualify()
    store.propose("softer")
    assert {r["status"] for r in store.trace()} == {"STALE"}
    with pytest.raises(Refused):
        store.release()
    store.qualify()
    store.release()
    assert store.approved.pressure_loop.kp == 1.6


def test_audit_chain_links():
    store = Store()
    store.propose("softer")
    store.reject()
    assert store.audit[1]["prev"] == store.audit[0]["hash"]


def test_api_flow():
    c = TestClient(app)
    assert c.get("/health").json() == {"status": "ok"}
    assert "Cleanroom BAS" in c.get("/").text
    assert set(c.get("/api/meta").json()["changes"]) == set(CHANGES)
    assert c.post("/api/trend?fault=damper").json()["diagnosis"][0]["cause"] == "damper"
    assert c.post("/api/change/no_interlock").status_code == 200
    assert c.post("/api/release").status_code == 409
    assert c.post("/api/trend?fault=nope").status_code == 404
