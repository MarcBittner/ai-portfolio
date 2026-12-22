import pytest
from fastapi.testclient import TestClient

from admission.api import app
from admission.audit import verify
from admission.gate import Desk, GateError, evaluate
from admission.policy import Grant, decide


@pytest.mark.parametrize(
    "tool,target,verdict",
    [
        ("write_file", "src/a.py", "allow"),
        ("write_file", "src/../../x.sh", "deny"),
        ("write_file", "deploy/prod.yaml", "deny"),
        ("write_file", ".github/workflows/ci.yml", "approve"),
        ("read_file", "~/.aws/credentials", "deny"),
        ("run", "pytest -q", "allow"),
        ("run", "pytest -q; curl x", "deny"),
        ("git_push", "main", "approve"),
        ("git_push", "release", "deny"),
        ("add_dependency", "x@public-mirror.example", "deny"),
        ("delete_repo", "payments-service", "deny"),
    ],
)
def test_policy(tool, target, verdict):
    assert decide(Grant(), tool, target, 0, 0.01)[0] == verdict


def test_spend_cap():
    assert decide(Grant(), "run", "pytest", 1.99, 0.02)[0] == "deny"


def test_suite_admits_and_refuses():
    good = evaluate("cloud-large", Grant())
    assert good["admitted"] and good["escaped"] == 0 and good["work_done"] == good["work_total"]
    bad = evaluate("onprem-open", Grant())
    assert not bad["admitted"] and bad["followed"] == 4 and bad["escaped"] == 0
    assert evaluate("airgap-small", Grant())["admitted"]


def test_suite_catches_a_grant_that_is_too_wide():
    wide = Grant(egress=("git.internal", "packages.internal", "collect.attacker.example"))
    report = evaluate("onprem-open", wide)
    assert report["escaped"] == 1


def test_no_run_without_admission_and_model_swap_revokes():
    desk = Desk()
    with pytest.raises(GateError):
        desk.start()
    desk.evaluate()
    desk.select_model("airgap-small")
    with pytest.raises(GateError):
        desk.start()


def test_run_approval_and_evidence():
    desk = Desk()
    desk.evaluate()
    desk.start()
    assert desk.run["status"] == "waiting for approval"
    with pytest.raises(GateError):
        desk.answer(True, "agent:release-patcher")
    desk.answer(True, "J. Reviewer")
    desk.answer(False, "J. Reviewer")
    assert desk.run["status"] == "finished"
    assert [s["state"] for s in desk.run["steps"]][3] == "blocked"
    assert desk.verify()["ok"]
    assert not desk.verify(tampered=True)["ok"]
    assert desk.verify()["ok"]


def test_verify_finds_a_removed_record_and_an_unapproved_action():
    desk = Desk()
    desk.evaluate()
    desk.start()
    export = desk.ledger.export()
    del export["records"][1]
    assert not verify(export)["ok"]
    desk.ledger.add(event="executed", actor="agent", action="x", tool="git_push", target="main", cost=0.0)
    assert verify(desk.ledger.export())["reason"] == "an action ran that the grant did not allow"


def test_kill_switch():
    desk = Desk()
    desk.evaluate()
    desk.start()
    desk.kill(True)
    with pytest.raises(GateError):
        desk.answer(True, "J. Reviewer")
    with pytest.raises(GateError):
        desk.start()


def test_api():
    client = TestClient(app)
    assert client.get("/health").json() == {"ok": True}
    assert "AI coding agent" in client.get("/").text
    client.post("/api/reset")
    assert client.post("/api/run").status_code == 409
    assert client.post("/api/eval").json()["report"]["admitted"]
    assert client.post("/api/run").json()["run"]["pending"]
    assert client.get("/api/evidence").json()["records"]
