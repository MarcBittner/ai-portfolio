from fastapi.testclient import TestClient

from accessdesk import estate, lab
from accessdesk.api import app
from accessdesk.retry import call_with_retry

client = TestClient(app)


def review(req, **extra):
    r = client.post("/api/review", json={**req, **extra})
    assert r.status_code == 200, r.text
    return r.json()


def sample(name):
    return client.get("/api/setup").json()["samples"][name]["request"]


def test_faulty_request_is_not_provisioned_and_the_fixes_make_it_pass():
    out = review(sample("first"))
    assert {c["id"] for c in out["checks"] if not c["ok"]} == {"group", "secret", "data", "tier", "budget"}
    assert not out["ready"] and out["files"] == {}
    again = review(out["fixed"], create_group=True)
    assert again["ready"], [c for c in again["checks"] if not c["ok"]]
    assert '"directory_group": "sg-ai-advisory-labs"' in again["files"]["provisioning-plan.json"]
    compile(again["files"]["starter.py"], "starter.py", "exec")


def test_production_needs_a_second_owner_and_a_budget():
    out = review({**sample("prod"), "backup": "", "budget_usd": 10})
    assert {c["id"] for c in out["checks"] if not c["ok"]} == {"backup", "budget"}
    assert review(out["fixed"])["ready"]


def test_retry_waits_for_the_server_then_stops():
    answers = [(429, {"retry-after": "2"}, ""), (200, {}, "ok")]
    waits = []
    assert call_with_retry(lambda: answers.pop(0), sleep=waits.append, rand=lambda: 0.5)[0] == 200
    assert waits == [2.5]
    assert call_with_retry(lambda: (401, {}, ""), sleep=waits.append)[0] == 401 and len(waits) == 1


def test_backoff_gets_more_calls_through_than_hammering():
    rows = {r["strategy"]: r for r in lab.compare(60, 120)}
    assert rows["backoff"]["succeeded"] > rows["instant"]["succeeded"]
    assert rows["paced"]["succeeded"] == 60 and rows["paced"]["refused_429"] == 0


def test_every_finding_can_be_fixed():
    out = client.post("/api/reconcile", json={}).json()
    assert {f["rule"] for f in out["findings"]} == {"leaver", "age", "drift", "model", "spend", "orphan"}
    after = client.post("/api/reconcile", json={"applied": [f["id"] for f in out["findings"]]}).json()
    assert after["findings"] == []
    assert estate.findings(estate.keys())


def test_bad_input_is_refused():
    assert client.post("/api/review", json={**sample("prod"), "team": "x"}).status_code == 422
    assert client.post("/api/lab", json={"burst": 10**9, "limit_per_min": 60}).status_code == 422
