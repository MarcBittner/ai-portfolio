from fastapi.testclient import TestClient

from matchgate import master, match, runs, synth
from matchgate.api import app

client = TestClient(app)


def _checks(run_id):
    return {c["check"]: c["passed"] for c in client.get(f"/api/runs/{run_id}").json()["checks"]}


def test_records_are_repeatable():
    assert synth.build() == synth.build()


def test_loose_run_fails_and_is_refused():
    client.post("/api/reset")
    passed = _checks("run-a")
    assert not passed["Precision is at least 97% in every segment"]
    assert not passed["Published profiles keep their field values (at most 2% lose one)"]
    assert not passed["Both SQL engines pick the same survivors"]
    refused = client.post("/api/runs/run-a/publish")
    assert refused.status_code == 409 and "Precision" in refused.json()["detail"]
    assert len(client.get("/api/state").json()["publications"]) == 1


def test_guarded_run_publishes_an_iceberg_snapshot_and_rolls_back():
    client.post("/api/reset")
    before = client.get("/api/profiles", params={"q": ""}).json()
    first = client.get("/api/state").json()["current_snapshot"]
    assert all(_checks("run-b").values())
    state = client.post("/api/runs/run-b/publish").json()
    assert state["current_snapshot"] != first and len(state["publications"]) == 2
    back = client.post("/api/rollback").json()
    assert back["current_snapshot"] == first
    assert client.get("/api/profiles", params={"q": ""}).json() == before
    assert client.post("/api/rollback").status_code == 409


def test_reviewer_decision_wins_over_the_score():
    client.post("/api/reset")
    wrong = client.get("/api/runs/run-a").json()["false_links"][0]
    a, b = wrong["a"]["id"], wrong["b"]["id"]
    assert client.post("/api/decisions", json={"a": a, "b": b, "same": False}).status_code == 200
    from matchgate.api import service

    result = service.result("run-a")
    assert result.cluster_of[a] != result.cluster_of[b]
    assert client.post("/api/decisions", json={"a": a, "b": "C1", "same": True}).status_code == 404


def test_published_ids_survive_a_merge():
    records = synth.build()
    published = runs.execute(runs.PUBLISHED, records, {}, {})
    candidate = runs.execute(runs.RUNS["run-a"], records, published.canonical, {})
    for old in set(published.canonical.values()):
        assert candidate.redirects.get(old, old) in candidate.canonical.values()


def test_engines_differ_only_without_explicit_null_order():
    rows = [
        {"canonical_id": "X", "field": "name", "value": v, "source": "crm", "record_id": v, "trust": 0.5, "age_days": d}
        for v, d in (("dated", 3), ("undated", None))
    ]
    for ranking, same in (("freshest_wins", False), ("trusted_then_fresh", True)):
        sql = master.survivor_sql(ranking, True)
        assert (not master.disagreements(master.on_duckdb(rows, sql), master.on_sqlite(rows, sql))) is same


def test_subsidiary_on_parent_domain_needs_a_matching_name():
    base = {"city": "Austin", "industry": "x", "employees": "1", "phone": None, "domain": "acme.example"}
    a = synth.Record("C1", "company", "crm", "s", "1", base | {"name": "Acme Robotics"})
    b = synth.Record("C2", "company", "crm", "s", "2", base | {"name": "Acme Capital"})
    assert match.score_pair(a, b, shared_domain_guard=False).rule == "same domain"
    assert match.score_pair(a, b, shared_domain_guard=True).rule is None


def test_profile_shows_provenance():
    client.post("/api/reset")
    first = client.get("/api/profiles").json()[0]
    detail = client.get(f"/api/profiles/{first['id']}").json()
    assert all(f["source"] for f in detail["fields"] if f["value"])
    assert client.get("/api/profiles/nope").status_code == 404
    assert client.get("/health").json() == {"status": "ok"}
