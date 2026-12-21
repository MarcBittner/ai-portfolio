import json

import pytest

from legalplan import llm, service
from legalplan.models import WebhookEvent

pytestmark = pytest.mark.django_db


def _signed(client, body: dict, event_id: str, signature: str | None = None):
    raw = json.dumps(body, sort_keys=True, separators=(",", ":")).encode("utf-8")
    sig = signature if signature is not None else service.sign_feed(raw)
    return client.post(
        "/api/v1/integrations/employer-feed",
        data=raw,
        content_type="application/json",
        HTTP_X_EVENT_ID=event_id,
        HTTP_X_SIGNATURE=sig,
    )


def test_employer_feed_updates_member_once(client, seeded):
    body = {"type": "member.coverage_changed", "employee_id": "M-1003", "coverage_start": "2025-11-01"}
    first = _signed(client, body, "evt-test-1")
    assert first.status_code == 200
    assert first.json()["status"] == "processed"
    assert "coverage_start" in first.json()["summary"]
    meta = client.get("/api/v1/meta").json()
    priya = next(m for m in meta["members"] if m["employee_id"] == "M-1003")
    assert priya["coverage_start"] == "2025-11-01"
    assert priya["last_feed_event"] == "evt-test-1"

    eligible = client.post("/api/v1/members/M-1003/eligibility", {"matter_type": "will_estate"}, format="json").json()
    assert eligible["eligible"] is True

    replay = _signed(client, body, "evt-test-1")
    assert replay.status_code == 200
    assert replay.json()["status"] == "duplicate"
    assert WebhookEvent.objects.filter(event_id="evt-test-1").count() == 1


def test_employer_feed_refuses_bad_signature(client, seeded):
    body = {"type": "member.status_changed", "employee_id": "M-1004", "status": "terminated"}
    response = _signed(client, body, "evt-bad-sig", signature="0" * 64)
    assert response.status_code == 401
    assert WebhookEvent.objects.count() == 0
    meta = client.get("/api/v1/meta").json()
    lena = next(m for m in meta["members"] if m["employee_id"] == "M-1004")
    assert lena["status"] == "active"

    missing_id = _signed(client, body, "")
    assert missing_id.status_code == 400


def test_simulated_feed_button_is_idempotent(client, seeded):
    first = client.post("/api/v1/integrations/employer-feed/simulate", {}, format="json")
    assert first.status_code == 200
    assert first.json()["status"] == "processed"
    second = client.post("/api/v1/integrations/employer-feed/simulate", {}, format="json")
    assert second.status_code == 200
    assert second.json()["status"] == "duplicate"
    webhooks = client.get("/api/v1/integrations/webhooks").json()["webhooks"]
    assert len(webhooks) == 1
    assert webhooks[0]["signature_valid"] is True


def test_assist_without_gateway_falls_back_to_rules(client, seeded):
    response = client.post(
        "/api/v1/assist/coverage",
        {"member_id": "M-1001", "question": "Is will and estate planning covered?"},
        format="json",
    )
    assert response.status_code == 200
    body = response.json()
    assert body["model"] is None
    assert body["answer_source"] == "rules"
    assert body["display_answer"] == body["rules_answer"]
    assert "100%" in body["rules_answer"]
    assert "gateway unavailable" in body["model_status"]
    assert body["guardrail"]["flagged"] is False


def test_assist_keeps_model_wording_when_numbers_match_facts(client, seeded, monkeypatch):
    monkeypatch.setattr(
        llm,
        "ask_coverage",
        lambda facts, question, visitor="": {
            "text": "Your Gold Legal Plan covers will and estate planning at 100% with no waiting period.",
            "tier": "fallback",
            "label": "small fallback model (CPU, qwen2.5-3b-instruct)",
            "cached": False,
        },
    )
    body = client.post(
        "/api/v1/assist/coverage",
        {"member_id": "M-1001", "question": "Is will and estate planning covered?"},
        format="json",
    ).json()
    assert body["answer_source"] == "model"
    assert body["model"]["tier"] == "fallback"
    assert "small fallback model" in body["model"]["label"]
    assert body["guardrail"]["flagged"] is False
    assert body["display_answer"] == body["model"]["text"]


def test_assist_guard_flags_model_numbers_not_in_plan_facts(client, seeded, monkeypatch):
    monkeypatch.setattr(
        llm,
        "ask_coverage",
        lambda facts, question, visitor="": {
            "text": "Will and estate planning is covered at 85% and costs $99 with a 60-day wait.",
            "tier": "fallback",
            "label": "small fallback model",
            "cached": False,
        },
    )
    body = client.post(
        "/api/v1/assist/coverage",
        {"member_id": "M-1001", "question": "Is will planning covered?"},
        format="json",
    ).json()
    assert body["guardrail"]["flagged"] is True
    assert "$99" in body["guardrail"]["unsupported"]
    assert "85%" in body["guardrail"]["unsupported"]
    assert "60-day" in body["guardrail"]["unsupported"]
    assert body["answer_source"] == "rules"
    assert body["display_answer"] == body["rules_answer"]
    assert body["model"]["text"].startswith("Will and estate")


def test_standards_reports_real_checks(client, seeded):
    response = client.get("/api/v1/standards")
    assert response.status_code == 200
    body = response.json()
    names = [check["name"] for check in body["checks"]]
    assert "Lint (ruff)" in names
    assert "Migrations" in names
    assert "Database engine" in names
    assert "API contract" in names
    assert body["api_version"] == "v1"
    migrations = next(check for check in body["checks"] if check["name"] == "Migrations")
    assert migrations["status"] == "pass"
    contract = next(check for check in body["checks"] if check["name"] == "API contract")
    assert "versioned routes" in contract["detail"]


def test_reset_restores_sample_data(client, seeded):
    client.post("/api/v1/members/M-1001/eligibility", {"matter_type": "will_estate"}, format="json")
    response = client.post("/api/v1/demo/reset", {}, format="json")
    assert response.status_code == 200
    matters = client.get("/api/v1/matters").json()["matters"]
    assert [m["code"] for m in matters] == ["MT-SAMPLE-01"]


def test_frontend_serves_built_index(client, seeded, tmp_path, settings):
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_text("<html><body>portal</body></html>", encoding="utf-8")
    (dist / "assets").mkdir()
    (dist / "assets" / "app.js").write_text("console.log(1)", encoding="utf-8")
    settings.WEB_DIST = dist
    root = client.get("/")
    assert root.status_code == 200
    assert b"portal" in b"".join(root.streaming_content)
    asset = client.get("/assets/app.js")
    assert asset.status_code == 200
    missing = client.get("/assets/nope.js")
    assert missing.status_code == 404
