import json
import os
import socket
import subprocess
import sys
import threading
from pathlib import Path

import uvicorn
from fastapi.testclient import TestClient

from releasegate import data, gate
from releasegate.app import app

client = TestClient(app)
ROOT = Path(__file__).resolve().parents[1]


def ready(release="R-4.12", **extra):
    state = {
        "release": release,
        "promoted": ["QA", "Stage"],
        "decisions": {f["id"]: {"verdict": "approved", "by": "QA"} for f in gate.compare(release)},
        "approvals": {r: "Sam" for r in gate.approvers(release)},
        "rollback_tested": True,
    }
    return dict(state, **extra)


def test_comparison_finds_the_unticketed_finance_charge_change():
    findings = gate.compare("R-4.12")
    assert [(f["field"], f["ticket"]) for f in findings] == [
        ("Finance charge", None), ("Loan term", "DOC-318"), ("Consent", "DOC-311")]
    assert [x["loan"] for x in findings[0]["loans"]] == [x["id"] for x in data.LOANS]


def test_unchanged_fields_are_not_reported():
    assert "Loan amount" not in {f["field"] for f in gate.compare("R-4.12")}


def test_production_waits_for_every_decision():
    state = ready()
    state["decisions"].pop(gate.compare("R-4.12")[0]["id"])
    answer = gate.promote(state, "Production")
    assert not answer["ok"]
    assert answer["blockers"] == ["Document difference not decided: Closing Disclosure: Finance charge"]
    assert answer["promoted"] == ["QA", "Stage"]


def test_rejected_difference_blocks_and_all_approved_goes():
    state = ready()
    assert gate.promote(state, "Production") == {"ok": True, "blockers": [], "promoted": ["QA", "Stage", "Production"]}
    state["decisions"][gate.compare("R-4.12")[0]["id"]]["verdict"] = "rejected"
    assert gate.blockers(state, "Production") == ["Document difference rejected, fix and rebuild: Closing Disclosure: Finance charge"]


def test_order_approvals_and_rollback():
    assert gate.blockers({"release": "R-4.12"}, "Stage") == ["Promote to QA first"]
    state = ready(approvals={}, rollback_tested=False)
    why = gate.blockers(state, "Production")
    assert "Approval missing: Compliance" in why and "Rollback not rehearsed" in why


def test_blackout_needs_a_hotfix_reason_and_the_it_director():
    state = ready(date="2027-01-02")
    assert gate.blockers(state, "Production") == ["Blackout on 2027-01-02: New Year freeze"]
    state["hotfix_reason"] = "wrong fee on a disclosure"
    assert gate.blockers(state, "Production") == ["Approval missing: IT director (hotfix during a blackout)"]
    state["approvals"]["IT director"] = "Lee"
    assert gate.blockers(state, "Production") == []


def test_open_tickets_and_dependency_hold_the_next_release():
    why = gate.blockers(ready("R-4.13", date="2027-01-12"), "Production")
    assert why == [
        "DOC-327 is In QA: Late charge after 10 days instead of 15",
        "IT-915 is Open: Rundeck node access for the new render host",
        "Dependency: Production needs compliance-rules 2027.01.0 first"]
    assert gate.conflicts("R-4.13") == ["R-4.13 and R-4.12 both change calc/finance_charge"]


def test_parity_drift_sync_and_rollback():
    base = {"release": "R-4.12"}
    assert gate.environments(base)["drift"] == {"Partner sandbox": ["compliance-rules", "doc-engine"]}
    assert gate.environments(dict(base, synced=["Partner sandbox"]))["drift"] == {}
    live = dict(base, promoted=["QA", "Stage", "Production"])
    assert gate.environments(live)["envs"]["Production"]["doc-engine"] == "4.12.0"
    assert gate.environments(dict(live, rolled_back=True))["envs"]["Production"]["doc-engine"] == "4.11.0"
    ahead = dict(live, promoted=[*live["promoted"], "Customer UAT"], rolled_back=True)
    assert "Customer UAT" in gate.environments(ahead)["drift"]
    assert "Customer UAT" not in gate.environments(dict(ahead, synced=["Customer UAT"]))["drift"]


def test_api_answers_and_names_the_wrong_field():
    assert client.get("/health").json() == {"ok": True}
    assert "Release gate" in client.get("/").text
    assert client.post("/api/promote", json={"state": {"release": "R-4.12"}, "target": "QA"}).json()["ok"]
    for body, field in (({"release": "R-9"}, "release"), ({"release": "R-4.12", "date": "2027-02-31"}, "date")):
        answer = client.post("/api/status", json=body)
        assert answer.status_code == 422 and answer.json()["detail"].startswith(field)
    assert "Finance charge (no ticket): not decided" in client.post("/api/runbook", json={"release": "R-4.12"}).json()["text"]
    assert set(client.get("/api/tooling").json()) == {"Jenkinsfile", "argocd-application.yaml", "promote.sh", "rundeck-job.yaml"}


def test_promote_script_exit_codes(tmp_path):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        assert thread.is_alive()
        thread.join(0.05)
    try:
        def run(state, target):
            path = tmp_path / "state.json"
            path.write_text(json.dumps(state))
            env = dict(os.environ, GATE_URL=f"http://127.0.0.1:{port}", PATH=f"{Path(sys.executable).parent}:{os.environ['PATH']}")
            script = ROOT / "src/releasegate/ops/promote.sh"
            return subprocess.run(["bash", str(script), str(path), target], check=False, capture_output=True, text=True, env=env, timeout=60)

        go = run(ready(), "Production")
        assert (go.returncode, go.stdout.strip()) == (0, "GO Production"), go.stderr
        blocked = run({"release": "R-4.12"}, "Production")
        assert blocked.returncode == 1 and "Promote to Stage first" in blocked.stdout
        assert run({"release": "R-9"}, "QA").returncode == 2
    finally:
        server.should_exit = True
        thread.join(10)
