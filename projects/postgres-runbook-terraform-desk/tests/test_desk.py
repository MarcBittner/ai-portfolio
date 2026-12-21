from fastapi.testclient import TestClient

from pgdesk import fleet, runbooks, tfplan
from pgdesk.api import app
from pgdesk.samples import SAMPLES

client = TestClient(app)


def test_fleet_flags_wraparound_and_cpu():
    f = fleet.fresh()
    ids = {x["id"] for x in fleet.findings(f["events-store"])}
    assert {"txid", "disk"} <= ids
    assert any(x["id"] == "cpu" and x["level"] == "act" for x in fleet.findings(f["payments-api"]))


def test_dry_run_changes_nothing():
    d = fleet.fresh()["ledger-primary"]
    res, after = runbooks.run("resize", d, apply=False)
    assert res["outcome"] == "dry-run" and after is d and d.instance_class == "db.r6g.xlarge"
    assert [s["state"] for s in res["log"]] == ["would run"] * 3


def test_apply_resizes_and_lowers_cpu():
    d = fleet.fresh()["payments-api"]
    res, after = runbooks.run("resize", d, apply=True)
    assert res["outcome"] == "applied"
    assert after.instance_class == "db.r6g.xlarge" and after.cpu_pct < d.cpu_pct


def test_failed_verification_rolls_back():
    d = fleet.fresh()["payments-api"]
    res, after = runbooks.run("resize", d, apply=True, inject_failure=True)
    assert res["outcome"] == "rolled back" and after is d
    assert [s["state"] for s in res["log"]][-3:] == ["undone"] * 3


def test_single_az_resize_is_refused():
    d = fleet.fresh()["webhooks"]
    res, _ = runbooks.run("resize", d, apply=True)
    assert res["outcome"] == "refused" and "Multi-AZ" in res["log"][0]["text"]


def test_freeze_clears_wraparound_risk():
    d = fleet.fresh()["events-store"]
    _, after = runbooks.run("freeze", d, apply=True)
    assert after.txid_age < fleet.WRAP_WARN


def test_freeze_refused_when_not_needed():
    res, _ = runbooks.run("freeze", fleet.fresh()["reporting"], apply=True)
    assert res["outcome"] == "refused"


def test_gate_verdicts_for_samples():
    got = {k: tfplan.gate(v["plan"]).verdict for k, v in SAMPLES.items()}
    assert got == {"window-resize": "allow", "immediate-resize": "approve", "shrink-storage": "block", "major-upgrade": "approve", "backups-off": "block"}


def test_gate_rejects_non_plan():
    r = client.post("/api/gate", json={"plan": {"x": 1}})
    assert r.status_code == 422


def test_api_resize_attaches_gated_terraform_plan():
    client.post("/api/reset")
    r = client.post("/api/run", json={"runbook": "resize", "database": "ledger-primary", "apply": False}).json()
    g = tfplan.gate(r["terraform_plan"])
    assert g.verdict == "allow" and g.changes == 1
    r2 = client.post("/api/run", json={"runbook": "resize", "database": "ledger-primary", "apply": True}).json()
    ch = r2["terraform_plan"]["resource_changes"][0]["change"]
    assert (ch["before"]["instance_class"], ch["after"]["instance_class"]) == ("db.r6g.xlarge", "db.r6g.2xlarge")


def test_health_and_reset():
    assert client.get("/health").json() == {"status": "ok"}
    client.post("/api/run", json={"runbook": "replica", "database": "payments-api", "apply": True})
    client.post("/api/reset")
    assert next(d for d in client.get("/api/fleet").json() if d["name"] == "payments-api")["replicas"] == 0
