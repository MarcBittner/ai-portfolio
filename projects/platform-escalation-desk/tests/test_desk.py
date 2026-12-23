from fastapi.testclient import TestClient

from escalations import ai, terraform
from escalations.app import ORIGINAL, app
from escalations.data import ALERTS

client = TestClient(app)


def setup_function():
    client.post("/api/reset")


def test_change_touches_only_the_named_service():
    after = terraform.change(ORIGINAL, "enrollment-api", "memory", 1024)
    before, now = terraform.services(ORIGINAL), terraform.services(after)
    assert now["enrollment-api"]["memory"] == 1024
    assert {n: s for n, s in now.items() if n != "enrollment-api"} == {
        n: s for n, s in before.items() if n != "enrollment-api"}
    assert terraform.diff(ORIGINAL, after).count("\n+ ") == 1


def test_invalid_task_size_is_refused():
    r = client.post("/api/alerts/enrollment-restarts/check", json={"value": 768}).json()
    assert not r["passed"]
    assert client.post("/api/alerts/enrollment-restarts/apply", json={"value": 768}).status_code == 409


def test_every_alert_can_be_fixed_and_written_up(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    for alert_id, value in (("enrollment-restarts", 1024), ("claims-logs", 365), ("batch-backups", 14)):
        assert client.post(f"/api/alerts/{alert_id}/apply", json={"value": value}).status_code == 200
        notes = client.post(f"/api/alerts/{alert_id}/notes").json()
        assert "Root cause" in notes["root_cause"] and "Tier 1" in notes["runbook"]
        assert "template" in notes["note"]
    state = client.get("/api/state").json()
    assert all(s["open_alerts"] == 0 for s in state["services"])


def test_values_below_the_standard_fail():
    for alert_id, value in (("claims-logs", 60), ("batch-backups", 1), ("enrollment-restarts", 512)):
        assert not client.post(f"/api/alerts/{alert_id}/check", json={"value": value}).json()["passed"]


def test_notes_need_an_applied_fix():
    assert client.post("/api/alerts/claims-logs/notes").status_code == 409


def test_model_text_with_an_invented_number_is_replaced():
    alert = ALERTS[0]
    out = ai.summary(alert, "memory 512 to 1024", chat=lambda *_: "enrollment-api failed 99 times.")
    assert "not in the record" in out["note"]
    good = ai.summary(alert, "memory 512 to 1024", chat=lambda *_: "enrollment-api ran out of memory.")
    assert good["text"] == "enrollment-api ran out of memory."


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


def test_model_may_write_the_service_name_in_words():
    out = ai.summary(ALERTS[0], "memory 512 to 1024", chat=lambda *_: "Enrollment API ran out of memory.")
    assert out["text"] == "Enrollment API ran out of memory."
