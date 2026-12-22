import pytest
from fastapi.testclient import TestClient

from itauto import api, intake


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    c = TestClient(api.app)
    c.post("/api/reset")
    return c


def run(client, item):
    return client.post(f"/api/inbox/{item}/run").json()


def fault(client, name, on=True):
    assert client.post(f"/api/faults/{name}", json={"on": on}).status_code == 200


def test_onboarding_is_verified_change_by_change(client):
    r = run(client, "onboard")
    assert r["status"] == "verified complete"
    assert all(s["before"] == "absent" and s["after"] == "present" for s in r["steps"])
    assert "Ines Duarte" not in {d["person"] for d in client.get("/api/state").json()["drift"]}


def test_opening_the_same_request_twice_changes_nothing(client):
    assert run(client, "onboard")["id"] == run(client, "onboard")["id"]
    assert len(client.get("/api/state").json()["runs"]) == 1


def test_an_ok_that_did_nothing_is_caught_by_the_read_back(client):
    fault(client, "slack-silent")
    r = run(client, "offboard")
    step = next(s for s in r["steps"] if s["system"] == "slack")
    assert [(a["reply"], a["ok"]) for a in step["attempts"]] == [("OK", False), ("OK", True)]
    assert client.get("/api/state").json()["metrics"]["bad_ok_caught"] == 1


def test_rate_limit_is_retried(client):
    fault(client, "google-429")
    r = run(client, "onboard")
    assert r["status"] == "verified complete"
    assert [a["reply"] for a in r["steps"][0]["attempts"]] == ["429 rate limited", "429 rate limited", "OK"]


def test_offline_laptop_hands_over_and_resume_repeats_nothing(client):
    fault(client, "device-offline")
    r = run(client, "offboard")
    assert r["status"] == "needs a person" and "device not reachable" in r["handoff"]
    failed = [s["system"] for s in r["steps"] if s["state"] == "failed"]
    assert failed == ["device"]
    assert all(s["state"] == "verified" for s in r["steps"] if s["system"] != "device")
    tries = {s["label"]: len(s["attempts"]) for s in r["steps"] if s["system"] != "device"}
    fault(client, "device-offline", False)
    again = client.post(f"/api/runs/{r['id']}/resume").json()
    assert again["status"] == "verified complete"
    assert {s["label"]: len(s["attempts"]) for s in again["steps"] if s["system"] != "device"} == tries


def test_production_access_waits_for_someone_else(client):
    r = run(client, "role")
    held = [s for s in r["steps"] if s["state"] == "waiting for approval"]
    assert [s["fact"] for s in held] == ["role:prod-data-read"] and not held[0]["attempts"]
    assert any(s["fact"] == "group:support" and not s["present"] and s["state"] == "verified" for s in r["steps"])
    assert client.post(f"/api/runs/{r['id']}/approve", json={"approver": "Priya Raman"}).status_code == 409
    done = client.post(f"/api/runs/{r['id']}/approve", json={"approver": "Ada Mwangi"}).json()
    assert done["status"] == "verified complete"


def test_no_free_seat_recovers_an_idle_one(client):
    r = run(client, "figma")
    assert r["status"] == "verified complete"
    assert [(s["present"], s["person"]) for s in r["steps"]] == [(False, "Kenji Sato"), (True, "Lena Fischer")]


def test_mfa_reset_needs_a_manager(client):
    r = run(client, "mfa")
    assert r["status"] == "waiting for approval" and not any(s["attempts"] for s in r["steps"])


def test_admin_from_chat_changes_nothing(client):
    r = run(client, "admin")
    assert r["status"] == "needs a person" and r["steps"] == []


def test_sweep_finds_and_closes_a_leaver_who_still_has_access(client):
    assert "Rosa Lima" in {d["person"] for d in client.get("/api/state").json()["drift"]}
    assert client.post("/api/sweep/Rosa Lima/fix").json()["status"] == "verified complete"
    assert "Rosa Lima" not in {d["person"] for d in client.get("/api/state").json()["drift"]}


def test_evidence_and_a_tampered_audit_trail(client):
    r = run(client, "offboard")
    ev = client.get(f"/api/runs/{r['id']}/evidence").json()
    assert ev["audit_chain_intact"] and any(c.startswith("CC6.3") for c in ev["controls"])
    api.desk.audit[1]["event"] = "nothing happened"
    assert not api.desk.audit_intact()


@pytest.mark.parametrize("reply", ["not json", '{"intent": "delete_everything"}', '{"intent":"app_access","app":"Datadog"}'])
def test_bad_model_replies_fall_back_to_rules(reply):
    got = intake.read("I need Figma please", chat=lambda *_: (reply, "test"))
    assert (got["intent"], got["app"], got["reader"]) == ("app_access", "Figma", "keyword rules")


def test_model_cannot_downgrade_an_admin_request():
    got = intake.read("Datadog admin please", chat=lambda *_: ('{"intent":"app_access","app":"Datadog"}', "test"))
    assert got["intent"] == "privileged_access"


def test_a_model_that_gives_up_does_not_hide_a_clear_request():
    got = intake.read("I need Linear for planning", chat=lambda *_: ('{"intent":"other","app":"Linear"}', "test"))
    assert (got["intent"], got["app"]) == ("app_access", "Linear")
