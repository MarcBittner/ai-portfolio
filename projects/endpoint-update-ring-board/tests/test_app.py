import json

import pytest
from fastapi.testclient import TestClient

from ringboard import policy, update
from ringboard.api import app
from ringboard.fleet import Fleet, Refused

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    client.post("/api/reset")


def release(board, platform):
    return next(r for r in board["releases"] if r["platform"] == platform)


def test_committed_policy_passes():
    assert policy.check(policy.load()) == []


@pytest.mark.parametrize("bad", [None, [], {}, {"gates": 1}])
def test_broken_policy_is_rejected_not_crashed(bad):
    assert policy.check(bad)


def test_release_without_tested_rollback_is_rejected():
    p = policy.load()
    p["releases"]["macos"]["rollback_tested"] = False
    assert policy.check(p) == ["macos: a release needs a tested rollback before it can ship."]
    assert client.post("/api/policy/check", json={"text": json.dumps(p)}).json()["ok"] is False
    assert client.post("/api/policy/check", json={"text": "{"}).json()["ok"] is False


def test_blocked_ring_cannot_be_promoted():
    r = client.post("/api/releases/macos/promote")
    assert r.status_code == 409 and "VPN" in r.json()["error"]


def test_guided_path_reaches_the_target():
    mac = release(client.get("/api/board").json(), "macos")
    assert mac["status"] == "Blocked" and mac["forecast"] < mac["target"]
    client.post("/api/releases/macos/fix")
    assert client.post("/api/releases/macos/promote").status_code == 409
    client.post("/api/advance")
    board = client.post("/api/releases/macos/promote").json()
    mac = release(board, "macos")
    assert mac["current_ring"] == "broad" and mac["status"] == "Will miss target"
    body = {"reason": "freeze", "owner": "lead", "days": 21, "control": "isolated"}
    mac = release(client.post("/api/releases/macos/exception", json=body).json(), "macos")
    assert mac["status"] == "On track" and mac["forecast"] >= mac["target"]


def test_forecast_matches_what_actually_happens():
    fleet = Fleet()
    fleet.fix("macos")
    expected = fleet.forecast("macos")
    while fleet.day < 14:
        fleet.advance()
        if fleet.gate("macos") and all(c["ok"] for c in fleet.gate("macos")):
            fleet.promote("macos")
    assert fleet.compliance("macos")["pct"] == expected


@pytest.mark.parametrize("days,owner", [(0, "a"), (31, "a"), (10, "")])
def test_open_ended_or_ownerless_exception_is_refused(days, owner):
    with pytest.raises(Refused):
        Fleet().add_exception("macos", "why", owner, days, "control")


def test_rollback_reverts_windows_but_not_macos():
    fleet = Fleet()
    before = {p: fleet.compliance(p)["installed"] for p in ("windows", "macos")}
    fleet.stop("windows")
    fleet.stop("macos")
    assert fleet.compliance("windows")["installed"] < before["windows"]
    assert fleet.compliance("macos")["installed"] == before["macos"]


def test_enforcing_a_rule_that_locks_out_too_many_is_refused():
    body = {"require": ["patched"], "mode": "enforce"}
    d = client.post("/api/security/access", json=body).json()
    assert d["allowed"] is False and d["blocked"] == sum(r["blocked"] for r in d["by_region"])
    assert client.post("/api/security/access", json={"require": [], "mode": "enforce"}).status_code == 409


def test_escrow_fixes_reachable_devices():
    assert client.post("/api/security/escrow").json()["fixed"] > 0
    assert client.post("/api/security/escrow").json()["fixed"] == 0


def test_update_without_a_model_uses_the_template():
    d = client.post("/api/update").json()
    assert d["written_by"] == "built-in template" and "macOS" in d["text"]


def test_model_draft_with_an_invented_number_is_rejected(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://model.invalid")
    monkeypatch.setattr(update.gateway, "chat", lambda *a, **k: ("macOS Windows Ubuntu iOS will hit 99.9% by Friday", "t", "m"))
    d = client.post("/api/update").json()
    assert d["written_by"] == "built-in template" and "rejected" in d["note"]


@pytest.mark.parametrize("source,text,why", [
    (["macOS: 1% now, forecast 2%. On track. 3 devices under an exception owned by Lead."], "macOS 1 2 3 excluded due to Lead", "cause"),
    (["macOS: 1% now, forecast 2%. On track. 3 devices under an exception owned by Lead."], "macOS 1 2, 3 left out", "exception"),
    (["macOS: 1% now, forecast 2%. Blocked."], "All platforms are on track. macOS 1 2", "on track"),
])
def test_model_draft_that_changes_the_meaning_is_rejected(source, text, why):
    assert any(why in p for p in update.problems(text, source))


def test_page_and_health():
    assert client.get("/health").status_code == 200
    assert "Release calendar" in client.get("/").text
