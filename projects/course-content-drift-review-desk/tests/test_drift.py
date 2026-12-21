import json

import pytest

from desk import services
from desk.models import AuditEntry, Fact, Lesson, Suggestion
from desk.seed import seed

pytestmark = pytest.mark.django_db


def fact(key):
    return Fact.objects.get(key=key)


def test_find_drift_ignores_current_values(seeded):
    assert services.find_drift("Start the 30-day free trial today.", fact("trial")) == []


def test_find_drift_reports_only_the_sentence(seeded):
    body = "Intro here. Our Team plan is $49 per seat per month. Other text."
    (d,) = services.find_drift(body, fact("price"))
    assert d["found"] == "49"
    assert d["before"] == "Our Team plan is $49 per seat per month."
    assert d["after"] == "Our Team plan is $59 per seat per month."


def test_roleplay_line_after_newline_is_bounded(seeded):
    body = "Prospect: Too much.\nRep: At $49 per seat per month you get it all."
    (d,) = services.find_drift(body, fact("price"))
    assert d["before"].startswith("Rep: At $49")


def test_scan_creates_one_suggestion_per_stale_claim_and_is_idempotent(seeded):
    first = services.scan_all()
    assert first["new_suggestions"] == 9
    assert services.scan_all()["new_suggestions"] == 0
    assert Suggestion.objects.filter(lesson__title="Trial FAQ").count() == 0


def test_approve_edits_the_lesson_and_writes_audit(seeded):
    services.scan_all()
    s = Suggestion.objects.get(lesson__title="Refund calls")
    services.decide(s.pk, True)
    lesson = Lesson.objects.get(title="Refund calls")
    assert "refund within 45 days" in lesson.body and "30 days" not in lesson.body
    assert AuditEntry.objects.get(suggestion=s).action == "approved"


def test_reject_leaves_the_lesson_alone(seeded):
    services.scan_all()
    s = Suggestion.objects.get(lesson__title="Refund calls")
    before = s.lesson.body
    services.decide(s.pk, False)
    s.lesson.refresh_from_db()
    assert s.lesson.body == before
    assert Suggestion.objects.get(pk=s.pk).status == "rejected"


def test_deciding_twice_conflicts(seeded):
    services.scan_all()
    s = Suggestion.objects.first()
    services.decide(s.pk, False)
    with pytest.raises(services.Conflict):
        services.decide(s.pk, True)


def test_approve_conflicts_when_lesson_text_moved_on(seeded):
    services.scan_all()
    s = Suggestion.objects.get(lesson__title="Refund calls")
    Lesson.objects.filter(pk=s.lesson_id).update(body="Rewritten by someone else.")
    with pytest.raises(services.Conflict):
        services.decide(s.pk, True)
    assert Suggestion.objects.get(pk=s.pk).status == "pending"


def test_changing_a_fact_after_approval_finds_the_lesson_again(seeded):
    services.scan_all()
    s = Suggestion.objects.get(lesson__title="Refund calls")
    services.decide(s.pk, True)
    f = fact("refund")
    f.current_value = "60"
    f.save()
    assert services.scan_all()["new_suggestions"] == 1
    again = Suggestion.objects.get(lesson__title="Refund calls", status="pending")
    assert (again.found_value, again.new_value) == ("45", "60")


def test_polish_accepts_a_draft_that_keeps_the_new_value(seeded):
    services.scan_all()
    s = Suggestion.objects.get(lesson__title="Refund calls")

    def chat(system, prompt, visitor):
        return "Offer a refund within 45 days of purchase.", "fallback", "Small model"

    services.polish(s.pk, chat=chat)
    s.refresh_from_db()
    assert s.draft_source == "model:fallback" and "Check the wording" in s.draft_label


def test_polish_rejects_a_draft_that_drops_the_new_value(seeded):
    services.scan_all()
    s = Suggestion.objects.get(lesson__title="Refund calls")
    original = s.draft
    services.polish(s.pk, chat=lambda *a: ("Sure, refunds are generous.", "offline", ""))
    s.refresh_from_db()
    assert s.draft == original and s.draft_source == "rule" and "rejected" in s.draft_label


def test_polish_survives_a_down_gateway(seeded):
    services.scan_all()
    s = Suggestion.objects.first()

    def boom(*a):
        raise OSError("down")

    services.polish(s.pk, chat=boom)
    s.refresh_from_db()
    assert s.draft_source == "rule" and "unavailable" in s.draft_label


def test_graphql_lists_and_decides(seeded, client):
    client.post("/api/scan")
    q = "{ suggestions(status: \"pending\") { id lessonTitle foundValue newValue } }"
    rows = client.post("/graphql", {"query": q}, content_type="application/json").json()
    first = rows["data"]["suggestions"][0]
    assert first["newValue"] and first["foundValue"] != first["newValue"]
    m = f"mutation {{ decide(id: {first['id']}, approve: true) {{ ok error }} }}"
    res = client.post("/graphql", {"query": m}, content_type="application/json").json()
    assert res["data"]["decide"]["ok"] is True
    again = client.post("/graphql", {"query": m}, content_type="application/json").json()
    assert again["data"]["decide"] == {"ok": False, "error": "already decided"}


def test_scan_job_is_recorded_with_its_result(seeded, client):
    body = client.post("/api/scan").json()
    assert body["status"] == "done"
    q = "{ jobs { kind status result } }"
    jobs = client.post("/graphql", {"query": q}, content_type="application/json").json()
    result = json.loads(jobs["data"]["jobs"][0]["result"])
    assert result["new_suggestions"] == 9


def test_editing_a_fact_rescans(seeded, client):
    client.post("/api/scan")
    f = fact("price")
    r = client.put(f"/api/facts/{f.pk}", {"value": "69"}, content_type="application/json")
    assert r.status_code == 200
    assert Suggestion.objects.filter(fact=f, new_value="69").exists()


@pytest.mark.parametrize("payload", [{}, {"value": ""}, {"value": "x" * 41}])
def test_fact_edit_validates(seeded, client, payload):
    f = fact("price")
    r = client.put(f"/api/facts/{f.pk}", payload, content_type="application/json")
    assert r.status_code == 400


def test_health_and_reset(seeded, client):
    assert client.get("/health").status_code == 200
    client.post("/api/scan")
    client.post("/api/reset")
    assert Suggestion.objects.count() == 0 and Lesson.objects.count() == 7
    seed()
