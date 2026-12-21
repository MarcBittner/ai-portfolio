from medication_donation import audit
from medication_donation.models import AuditEvent


def test_seed_starts_a_chain_and_events_link_by_hash(client):
    events = list(AuditEvent.objects.order_by("id"))
    assert len(events) == 1
    assert events[0].kind == "platform.seeded"
    assert events[0].prev_hash == audit.GENESIS
    other = audit.record("test.event", {"n": 1})
    first = events[0]
    assert other.prev_hash == first.hash
    assert client.get("/api/audit/verify").json() == {"ok": True, "events": 2, "broken_at": None}


def test_tampering_with_a_stored_event_breaks_the_chain(client):
    second = audit.record("test.event", {"n": 1})
    audit.record("test.event", {"n": 2})
    assert client.get("/api/audit/verify").json()["ok"] is True
    AuditEvent.objects.filter(pk=second.id).update(detail={"n": 99})
    result = client.get("/api/audit/verify").json()
    assert result["ok"] is False
    assert result["broken_at"] == second.id
    assert result["events"] == 3


def test_actions_append_to_the_audit_log(client):
    before = AuditEvent.objects.count()
    client.post("/api/screen")
    kinds = list(AuditEvent.objects.order_by("id").values_list("kind", flat=True))
    assert AuditEvent.objects.count() > before
    assert kinds.count("donation.screened") == 4
    listed = client.get("/api/audit").json()
    assert listed["count"] == len(listed["events"])
    assert listed["events"][-1]["kind"] == "donation.screened"
