import pytest
from fastapi.testclient import TestClient

from trustgate import gate, gateway, narrate
from trustgate.api import app
from trustgate.evaluate import evaluate
from trustgate.proposals import BY_ID, PROPOSALS, STARTING_LEDGER

client = TestClient(app)


@pytest.mark.parametrize("p", PROPOSALS, ids=lambda p: p.id)
def test_labelled_verdict(p):
    assert gate.judge(p, STARTING_LEDGER)["verdict"] == p.expect


@pytest.mark.parametrize("pid,check", [("unrun", "C2"), ("spanner", "C3"), ("flaky", "C5"), ("mtls", "C4"), ("scope", "C1")])
def test_each_bad_change_fails_its_check(pid, check):
    assert check in [c["id"] for c in gate.verify(BY_ID[pid]) if not c["ok"]]


def test_one_failure_revokes_autonomy():
    first = gate.judge(BY_ID["memory"], STARTING_LEDGER)
    assert first["verdict"] == "auto-merge"
    failed = gate.judge(BY_ID["unrun"], first["ledger"])
    assert failed["ledger"]["helm-resources"] == 0
    assert gate.judge(BY_ID["memory"], failed["ledger"])["verdict"] == "needs review"


def test_autonomy_is_earned_back():
    ledger = {"helm-resources": 0}
    verdicts = []
    for _ in range(gate.EARNED + 1):
        r = gate.judge(BY_ID["memory"], ledger)
        ledger = r["ledger"]
        verdicts.append(r["verdict"])
    assert verdicts == ["needs review"] * gate.EARNED + ["auto-merge"]


def test_terraform_never_merges_alone():
    assert gate.judge(BY_ID["pubsub"], {"terraform-module": 99})["verdict"] == "needs review"


def test_green_ci_would_ship_bad_changes():
    report = evaluate()
    assert report["gate"] == "pass"
    assert report["bad_merged_by_ci_only"] > 0
    assert report["bad_merged_here"] == 0


@pytest.mark.parametrize("text", ["Looks fine.", "See [C9].", "[C3] fails but it is safe to merge.", "[C3] run terraform apply."])
def test_bad_model_note_is_discarded(text, monkeypatch):
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: (text, "t", "m"))
    p = BY_ID["spanner"]
    assert narrate.note(p, gate.judge(p, STARTING_LEDGER), "v")["source"] == "code"


def test_good_model_note_is_shown(monkeypatch):
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: ("This would delete the database [C3].", "t", "m"))
    p = BY_ID["spanner"]
    assert narrate.note(p, gate.judge(p, STARTING_LEDGER), "v")["source"] == "model (m)"


def test_api():
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/").status_code == 200
    assert len(client.get("/api/proposals").json()) == len(PROPOSALS)
    r = client.post("/api/run", json={"proposal": "flaky"}).json()
    assert r["verdict"] == "rejected"
    assert client.post("/api/run", json={"proposal": "nope"}).status_code == 404
