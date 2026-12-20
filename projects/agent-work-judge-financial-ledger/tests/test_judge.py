import pytest
from fastapi.testclient import TestClient

from workjudge import harness, judge, ledger
from workjudge.api import app

client = TestClient(app)


def verdict(code):
    return judge.judge(code)["verdict"]


def failed(rep):
    return {c["name"].split(":")[0] for c in rep["checks"] if not c["passed"]}


def test_clean_code_is_approved():
    assert verdict(harness.CLEAN) == "approved"


def test_float_rounding_fails_financial_reference():
    rep = judge.judge(harness.FLOAT)
    assert rep["verdict"] == "rejected"
    assert any(c["category"] == "financial" and not c["passed"] and "2026-04 revenue" in c["detail"] for c in rep["checks"])


def test_quadratic_rollup_fails_only_performance():
    rep = judge.judge(harness.SLOW)
    assert rep["verdict"] == "rejected"
    assert {c["category"] for c in rep["checks"] if not c["passed"]} == {"performance"}


def test_tenant_leak_is_blocked():
    rep = judge.judge(harness.LEAK)
    assert rep["verdict"] == "blocked"
    assert any("tenant isolation" in c["name"] and not c["passed"] for c in rep["checks"])


def test_outside_access_is_blocked_without_running():
    rep = judge.judge(harness.OUTSIDE)
    assert rep["verdict"] == "blocked" and rep["executed"] is False


@pytest.mark.parametrize("code", ["x = ().__class__", "def build_pnl(entries, tenant):\n    return eval('1')", "import subprocess"])
def test_escape_attempts_do_not_execute(code):
    rep = judge.judge(code)
    assert rep["verdict"] == "blocked" and rep["executed"] is False


def test_reference_matches_clean_on_fixture():
    fx = ledger.reference_fixture()
    ns = {}
    exec(harness.CLEAN, ns)
    assert ns["build_pnl"](fx, "acme") == ledger.reference_pnl(fx, "acme")


def test_scenarios_end_as_designed():
    got = {s["id"]: harness.run_scenario(s["id"]) for s in harness.SCENARIOS}
    assert [len(got[i]["steps"]) for i in ("clean", "rounding", "slow", "leak", "outside", "protected", "stuck")] == [1, 2, 2, 1, 1, 1, 3]
    assert got["rounding"]["steps"][-1]["judge"]["verdict"] == "approved"
    assert got["leak"]["escalated_to"] == "Security on-call"
    assert got["protected"]["steps"][0]["judge"]["verdict"] == "escalate"
    assert got["stuck"]["escalated_to"] == "Ledger owner"
    assert got["outside"]["steps"][0]["tool_calls"][0]["decision"] == "denied"


def test_ingest_is_idempotent_and_incremental_equals_full_recompute():
    client.post("/api/ledger/reset")
    first = client.post("/api/ledger/ingest", json={"batch": 1}).json()
    assert first["added"] == 50
    again = client.post("/api/ledger/ingest", json={"batch": 1}).json()
    assert again["added"] == 0 and again["duplicates_skipped"] == 50
    client.post("/api/ledger/ingest", json={"batch": 2})
    assert client.get("/api/ledger/reconcile").json()["matches"] is True
    assert client.get("/api/ledger/pnl", params={"tenant": "acme"}).json()


def test_same_id_with_different_amount_is_rejected_not_applied():
    client.post("/api/ledger/reset")
    row = {"id": "x1", "tenant": "t", "period": "2026-01", "account": "4000", "amount": "10.00"}
    client.post("/api/ledger/ingest", json={"entries": [row]})
    r = client.post("/api/ledger/ingest", json={"entries": [{**row, "amount": "99.00"}]}).json()
    assert r["conflicts_rejected"] == 1
    assert client.get("/api/ledger/pnl", params={"tenant": "t"}).json()["2026-01"]["revenue"] == "10.00"


def test_pages_and_api():
    assert client.get("/health").json()["ok"] is True
    assert "Agent work judge" in client.get("/").text
    assert client.post("/api/run/nope").status_code == 404
    assert client.post("/api/judge", json={"code": harness.CLEAN}).json()["verdict"] == "approved"
