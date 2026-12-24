from fastapi.testclient import TestClient

from monconfig.api import app
from monconfig.data import SERVICES
from monconfig.standards import CHECKS, apply_fixes, run_checks

client = TestClient(app)


def test_queue_blocks_the_flawed_drafts_only():
    ready = {s["id"]: s["ready"] for s in client.get("/api/services").json()}
    assert ready == {"checkout-api": False, "claims-portal": False, "member-login": True,
                     "rating-batch": False, "notify-worker": False, "reporting-ui": True}


def test_fixing_the_failed_checks_makes_every_service_ready():
    for svc in SERVICES:
        failed = [c["id"] for c in run_checks(svc, svc["draft"]) if not c["passed"]]
        body = client.get(f"/api/services/{svc['id']}", params={"fix": failed}).json()
        assert body["ready"], svc["id"]


def test_each_check_fails_on_at_least_one_submitted_draft():
    failed = {c["id"] for s in SERVICES for c in run_checks(s, s["draft"]) if not c["passed"]}
    assert failed == {check[0] for check in CHECKS}


def test_fixes_do_not_change_the_submitted_draft():
    svc = SERVICES[0]
    before = run_checks(svc, svc["draft"])
    apply_fixes(svc, ["zone-scope", "alert-delay", "log-masking"])
    assert run_checks(svc, svc["draft"]) == before


def test_missing_zone_rule_pages_production_for_staging():
    problems = client.get("/api/services/checkout-api").json()["problems"]
    staging = next(p for p in problems if p["environment"] == "staging")
    assert staging["paged"] and not staging["passed"]


def test_change_record_refused_while_blocked_then_issued():
    assert client.get("/api/services/claims-portal/change-record").status_code == 409
    fixes = ["alert-coverage", "log-masking", "least-privilege"]
    ok = client.get("/api/services/claims-portal/change-record", params={"fix": fixes})
    assert ok.status_code == 200
    assert "## Rollback" in ok.text and "builtin:alerting.profile" in ok.text


def test_own_log_line_leaks_until_the_rule_is_added():
    line = {"line": "card 4111 1111 1111 1111 for sam@example.com"}
    assert client.post("/api/services/checkout-api/mask", json=line).json()["leaked"] == ["card"]
    fixed = client.post("/api/services/checkout-api/mask", json={**line, "fixes": ["log-masking"]}).json()
    assert fixed == {"stored": "card <card> for <email>", "leaked": []}


def test_unknown_service_and_fix_are_rejected():
    assert client.get("/api/services/nope").status_code == 404
    assert client.get("/api/services/member-login", params={"fix": "nope"}).status_code == 422
