import shutil
import subprocess

import pytest
from fastapi.testclient import TestClient

from linuxbench.api import app
from linuxbench.cases import CASES

client = TestClient(app)


def post(case, *steps):
    actions = [{"type": t, "id": i} for t, _, i in (s.partition(":") for s in steps)]
    r = client.post("/api/replay", json={"case": case, "actions": actions})
    assert r.status_code == 200, r.text
    return r.json()


@pytest.mark.parametrize("case", CASES)
def test_proof_fix_checks_close_gives_the_note(case):
    proof, right = CASES[case]["proof"][0], CASES[case]["right"]
    out = post(case, f"run:{proof}", f"fix:{right}", "verify", "close")
    assert out["note"]["cause"] == CASES[case]["cause"]
    assert out["note"]["evidence"] and out["note"]["dead_ends"] == 0


@pytest.mark.parametrize("case", CASES)
def test_wrong_fixes_leave_it_broken(case):
    wrong = [f"fix:{k}" for k in CASES[case]["fixes"] if k != CASES[case]["right"]]
    out = post(case, f"run:{CASES[case]['proof'][0]}", *wrong, "verify", "close")
    assert out["note"] is None and out["log"][-1]["title"] == "Not closed"


def test_a_fix_without_evidence_does_not_close():
    out = post("disk", "fix:shipper", "run:lsof", "verify", "close")
    assert out["note"] is None and "shows why" in out["log"][-1]["text"]


def test_a_change_after_the_check_needs_a_new_check():
    out = post("disk", "run:lsof", "fix:shipper", "verify", "fix:jenkins", "close")
    assert out["note"] is None


def test_bad_input_is_refused():
    for body in (
        {"case": "nope"},
        {"case": "disk", "actions": [{"type": "run", "id": "rm"}]},
        {"case": "disk", "actions": [{"type": "verify"}] * 61},
    ):
        assert client.post("/api/replay", json=body).status_code == 422
    assert client.get("/health").json() == {"ok": True}
    assert "Linux fault bench" in client.get("/").text
    assert set(client.get("/api/start").json()) == set(CASES)


@pytest.mark.skipif(not shutil.which("bash"), reason="no bash")
@pytest.mark.parametrize("case", CASES)
def test_the_prevention_script_parses(case):
    subprocess.run(["bash", "-n"], input=CASES[case]["script"], text=True, check=True)
