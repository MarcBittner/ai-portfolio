import pytest
from fastapi.testclient import TestClient

from team_api import events, graph, limits, llm, review
from team_api.api import app
from team_api.data import SAMPLE_REQUESTS, teams

BOOK = "{ games(first: 3) { id opponent lineup(first: 2) { firstName guardianEmail } } }"
ALL = {"games:read", "roster:read", "guardians.contact:read"}


def hawks():
    return teams()["hawks"]


def test_granted_fields_resolve():
    r = graph.execute(BOOK, hawks(), ALL)
    assert r["status"] == "ok"
    assert r["data"]["games"][0]["lineup"][0]["guardianEmail"].endswith("@example.com")


def test_missing_scope_hides_only_that_field():
    r = graph.execute(BOOK, hawks(), ALL - {"guardians.contact:read"})
    assert r["denied"] == ["guardians.contact:read"]
    player = r["data"]["games"][0]["lineup"][0]
    assert player["firstName"] and player["guardianEmail"] is None


@pytest.mark.parametrize("query", [
    "{ players { guardianPhone } }",
    "{ p: players { g: guardianPhone } }",
    "query { ...F } fragment F on Query { players { guardianPhone } }",
])
def test_aliases_and_fragments_do_not_bypass_scopes(query):
    r = graph.execute(query, hawks(), {"roster:read"})
    assert r["denied"] == ["guardians.contact:read"]
    assert "555-" not in str(r["data"])


def test_other_team_is_unreachable():
    r = graph.execute('mutation { postponeGame(id: "rockets-g5") { id } }', hawks(),
                      {"games:write"})
    assert r["data"] == {"postponeGame": None}
    assert "not found" in r["errors"][0]


def test_expensive_query_refused_before_running():
    q = "{ players(first: 50) { games(first: 50) { lineup { firstName } } } }"
    r = graph.execute(q, hawks(), ALL)
    assert r["status"] == "too_expensive" and r["data"] is None


def test_fragment_cost_is_counted():
    q = "{ players(first: 50) { ...F } } fragment F on Player { games(first: 50) { id } }"
    assert graph.cost(q) > graph.MAX_COST


def test_needed_scopes_come_from_the_query():
    assert graph.needed_scopes(BOOK) == sorted(ALL)


def test_deprecated_field_still_works_and_is_reported_through_aliases():
    r = graph.execute("{ games(first: 1) { where: location } }", hawks(), {"games:read"})
    assert r["status"] == "ok" and r["data"]["games"][0]["where"]
    assert [d["field"] for d in r["deprecated"]] == ["Game.location"]
    assert graph.execute(BOOK, hawks(), ALL)["deprecated"] == []


def test_bucket_allows_burst_then_429_with_retry_after():
    r = limits.burst(15)
    assert r["ok"] == 10 and r["limited"] == 5
    assert all(row["retry_after"] >= 1 for row in r["rows"] if row["status"] == 429)
    b = limits.Bucket(0.0)
    for _ in range(limits.CAPACITY):
        assert b.take(0.0)[0]
    assert b.take(0.0) == (False, 2)
    assert b.take(2.0)[0]


def test_slow_receiver_applies_twice_without_dedupe():
    games = hawks()["games"]
    assert events.deliver(games, "slow", False)["duplicates_applied"] == 4
    assert events.deliver(games, "slow", True)["duplicates_applied"] == 0


def test_outage_dead_letters_and_old_secret_delivers_nothing():
    games = hawks()["games"]
    assert events.deliver(games, "outage", True)["dead_letters"] == ["evt_001", "evt_002"]
    assert events.deliver(games, "old_secret", True)["applied"] == 0


def test_audit_detects_an_edited_row_and_tracks_deprecated_callers():
    log = events.Audit()
    for _ in range(3):
        log.add("a", "hawks", "graphql", "forbidden", [], ["Game.location"])
    assert log.verify() is None
    assert log.deprecated_usage() == [{"field": "Game.location", "app": "a", "team": "hawks", "calls": 3}]
    log.rows[1]["result"] = "ok"
    assert log.verify() == 2


def test_review_flags_over_asking():
    r = review.scope_review("Texts each family a reminder the day before their child's game.",
                            ["games:read", "games:write", "roster:read", "guardians.contact:read",
                             "payments:read"], False)
    assert r["over_asked"] == ["games:write", "payments:read"]
    assert r["grant"] == ["games:read", "guardians.contact:read", "roster:read"]


def test_invented_scope_from_model_is_rejected(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply('{"scopes": ["admin:all"]}', "free", "m"))
    r = review.scope_review("Shows the schedule and scores.", ["games:read"], True)
    assert r["needed"] == ["games:read"] and "rejected" in r["source"]


def test_sample_requests_triage_offline():
    got = [review.triage(s, False)["id"] for s in SAMPLE_REQUESTS]
    assert got == ["live-scoring", "game-webhooks", "bulk-export", "sandbox-team"]


def test_http_flow():
    c = TestClient(app)
    h = {"x-visitor-id": "t"}
    body = {"app": "game-day-texts", "team": "hawks", "query": BOOK}
    assert c.post("/graphql", json=body, headers=h).status_code == 403
    c.post("/api/install", json={"app": "game-day-texts", "team": "hawks",
                                 "scopes": ["games:read"]}, headers=h)
    assert c.post("/graphql", json=body, headers=h).json()["status"] == "forbidden"
    old = c.post("/graphql", json=body | {"query": "{ games { location } }"}, headers=h)
    assert old.headers["sunset"] == graph.SUNSET
    assert c.get("/api/deprecations", headers=h).json()["usage"][0]["app"] == "game-day-texts"
    codes = [c.post("/graphql", json=body, headers=h).status_code for _ in range(12)]
    assert 429 in codes
    assert c.post("/api/audit/tamper", headers=h).json()["broken_at"]
    assert c.get("/health").json() == {"status": "ok"}
