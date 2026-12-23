import pytest
from fastapi.testclient import TestClient

from cutovergate import app as web
from cutovergate import gate
from cutovergate.build import build

REASON = "Reversed claims were never paid, so no screening happened."


@pytest.fixture(scope="module")
def results():
    return build()


def test_first_build_is_blocked_by_all_three_causes(results):
    verdict = gate.evaluate(results, False, False)
    assert not verdict["ready"]
    assert [b["cause"] for b in verdict["blockers"]] == ["person_match", "type_1_codes", "reversed_claims"]
    assert [c["name"] for c in verdict["checks"] if not c["passed"]] == ["one_row_per_real_person"]


def test_passing_tests_do_not_mean_the_numbers_match(results):
    verdict = gate.evaluate(results, True, False)
    assert all(c["passed"] for c in verdict["checks"])
    assert "type_1_codes" in [b["cause"] for b in verdict["blockers"]]


def test_both_fixes_leave_only_the_legacy_fault(results):
    verdict = gate.evaluate(results, True, True)
    assert not verdict["ready"]
    assert {d["cause"] for d in verdict["differences"]} == {"reversed_claims"}
    assert all(d["claim_id"] and d["measure"] == "breast_screen" for d in verdict["differences"])


def test_sign_off_needs_a_real_reason(results):
    assert not gate.evaluate(results, True, True, "ok")["ready"]
    assert gate.evaluate(results, True, True, REASON)["ready"]


def test_sign_off_does_not_cover_other_differences(results):
    assert not gate.evaluate(results, False, True, REASON)["ready"]


def test_api_refuses_to_promote_until_the_gate_passes(results, monkeypatch):
    monkeypatch.setattr(web, "results", lambda: results)
    client = TestClient(web.app)
    assert client.get("/health").json()["variants"] == 4
    assert client.post("/api/promote", json={}).status_code == 409
    ok = client.post("/api/promote", json={"match_by_person": True, "include_type_1": True, "reason": REASON})
    assert ok.json()["to"] == "PRD"
