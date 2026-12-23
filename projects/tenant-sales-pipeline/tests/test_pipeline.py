import pytest
from fastapi.testclient import TestClient

from tenantsales.app import app
from tenantsales.engine import DuckEngine
from tenantsales.pipeline import Pipeline


@pytest.fixture(scope="module")
def shared():
    return Pipeline(DuckEngine())


@pytest.fixture
def pipeline(shared):
    shared.reset()
    return shared


def states(pipeline):
    return {f["country"]: f["state"] for f in pipeline.feeds}


def test_clean_night(pipeline):
    pipeline.run("clean")
    assert set(states(pipeline).values()) == {"Complete"}
    assert not pipeline.quarantine and not pipeline.alerts
    assert pipeline.merge["inserted"] == 72
    assert all(m["not_billable"] == 0 and m["reported"] == 12 for m in pipeline.gold)


@pytest.mark.parametrize("scenario,state", [("pe_late", "Late"), ("pe_renamed", "Blocked")])
def test_missing_peru_blocks_billing_until_corrected(pipeline, scenario, state):
    pipeline.run(scenario)
    assert states(pipeline) == {"Chile": "Complete", "Peru": state, "Colombia": "Complete"}
    assert sum(m["not_billable"] for m in pipeline.gold) == 24
    pipeline.load_corrected()
    assert sum(m["not_billable"] for m in pipeline.gold) == 0
    assert pipeline.merge["inserted"] == 24


def test_contract_holds_each_bad_row_with_its_reason(pipeline):
    pipeline.run("cl_bad_rows")
    reasons = sorted(r["reason"] for r in pipeline.quarantine)
    assert reasons.count("second report for the same store and day") == 4
    assert "sales are negative or empty" in reasons
    assert "store is not in the lease register" in reasons
    assert "over 5 times the usual day for this store" in reasons
    assert states(pipeline)["Chile"] == "Incomplete"


def test_wrong_currency_is_held(pipeline):
    pipeline.run("co_currency")
    assert len(pipeline.quarantine) == 7
    assert states(pipeline)["Colombia"] == "Incomplete"


def test_each_run_starts_from_yesterday(pipeline):
    pipeline.run("clean")
    pipeline.run("pe_renamed")
    assert next(f for f in pipeline.feeds if f["country"] == "Peru")["landed"] == 0


def test_replay_is_idempotent(pipeline):
    pipeline.run("clean")
    first = (pipeline.gold, len(pipeline.silver))
    pipeline.load_corrected()
    assert (pipeline.gold, len(pipeline.silver)) == first
    assert pipeline.merge["inserted"] == 0 and pipeline.merge["changed"] == 0


def test_stream_drops_duplicates_and_keeps_late_events(pipeline):
    pipeline.run("clean")
    d = pipeline.doors
    assert d["duplicates"] > 0 and d["late"] > 0
    assert d["counted"] == d["read"] - d["duplicates"] == 6 * 72
    assert sum(m["visitors"] for m in pipeline.gold) == d["visitors"]


def test_api():
    client = TestClient(app)
    assert client.get("/health").status_code == 200
    assert "tenant sales" in client.get("/").text
    body = client.post("/api/run", json={"scenario": "cl_timeout"}).json()
    assert body["steps"][0]["attempts"] == 2
    assert client.post("/api/run", json={"scenario": "nope"}).status_code == 422
    assert client.post("/api/reset").json()["run"] == 0
