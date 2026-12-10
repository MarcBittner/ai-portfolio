import pytest
from fastapi.testclient import TestClient

from partner_api import events, graph, llm, review
from partner_api.api import app
from partner_api.data import businesses

BOOK = "{ appointments(first: 3) { id service client { firstName email } } }"
ALL = {"appointments:read", "clients:read", "clients.contact:read"}


def fern():
    return businesses()["fern"]


def test_granted_fields_resolve():
    r = graph.execute(BOOK, fern(), ALL)
    assert r["status"] == "ok"
    assert r["data"]["appointments"][0]["client"]["email"].endswith("@example.com")


def test_missing_scope_hides_only_that_field():
    r = graph.execute(BOOK, fern(), ALL - {"clients.contact:read"})
    assert r["denied"] == ["clients.contact:read"]
    row = r["data"]["appointments"][0]
    assert row["client"]["firstName"] and row["client"]["email"] is None


@pytest.mark.parametrize("query", [
    "{ clients { email } }",
    "{ c: clients { e: email } }",
    "query { ...F } fragment F on Query { clients { email } }",
])
def test_aliases_and_fragments_do_not_bypass_scopes(query):
    r = graph.execute(query, fern(), {"clients:read"})
    assert r["denied"] == ["clients.contact:read"]
    assert "@example.com" not in str(r["data"])


def test_other_business_is_unreachable():
    r = graph.execute('mutation { cancelAppointment(id: "harbor-a1") { id } }', fern(),
                      {"appointments:write"})
    assert r["data"] == {"cancelAppointment": None}
    assert "not found" in r["errors"][0]


def test_expensive_query_refused_before_running():
    q = "{ clients(first: 50) { appointments(first: 50) { client { firstName } } } }"
    r = graph.execute(q, fern(), ALL)
    assert r["status"] == "too_expensive" and r["data"] is None


def test_fragment_cost_is_counted():
    q = "{ clients(first: 50) { ...F } } fragment F on Client { appointments(first: 50) { id } }"
    assert graph.cost(q) > graph.MAX_COST


def test_needed_scopes_come_from_the_query():
    assert graph.needed_scopes(BOOK) == sorted(ALL)


def test_slow_receiver_applies_twice_without_dedupe():
    appts = fern()["appointments"]
    assert events.deliver(appts, "slow", False)["duplicates_applied"] == 4
    assert events.deliver(appts, "slow", True)["duplicates_applied"] == 0


def test_outage_dead_letters_and_old_secret_delivers_nothing():
    appts = fern()["appointments"]
    assert events.deliver(appts, "outage", True)["dead_letters"] == ["evt_001", "evt_002"]
    assert events.deliver(appts, "old_secret", True)["applied"] == 0


def test_audit_detects_an_edited_row():
    log = events.Audit()
    for _ in range(3):
        log.add("a", "fern", "graphql", "forbidden", [])
    assert log.verify() is None
    log.rows[1]["result"] = "ok"
    assert log.verify() == 2


def test_review_flags_over_asking():
    r = review.scope_review("Texts each client a reminder before their appointment.",
                            ["appointments:read", "clients:read", "clients.contact:read",
                             "sales:read"], False)
    assert r["over_asked"] == ["sales:read"]
    assert "sales:read" not in r["grant"]


def test_invented_scope_from_model_is_rejected(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply('{"scopes": ["admin:all"]}', "free", "m"))
    r = review.scope_review("A dashboard of sales.", ["sales:read"], True)
    assert r["needed"] == ["sales:read"] and "rejected" in r["source"]


def test_sample_requests_triage_offline():
    from partner_api.data import SAMPLE_REQUESTS

    got = [review.triage(s, False)["id"] for s in SAMPLE_REQUESTS]
    assert got == ["online-booking", "appointment-webhooks", "bulk-export", "sandbox-tenant"]


def test_http_flow():
    c = TestClient(app)
    h = {"x-visitor-id": "t"}
    body = {"app": "reminder-bot", "business": "fern", "query": BOOK}
    assert c.post("/graphql", json=body, headers=h).status_code == 403
    c.post("/api/install", json={"app": "reminder-bot", "business": "fern",
                                 "scopes": ["appointments:read"]}, headers=h)
    assert c.post("/graphql", json=body, headers=h).json()["status"] == "forbidden"
    assert c.post("/api/audit/tamper", headers=h).json()["broken_at"]
    assert c.get("/health").json() == {"status": "ok"}
