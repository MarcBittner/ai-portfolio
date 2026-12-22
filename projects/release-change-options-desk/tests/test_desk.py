import csv
import io
import itertools

from fastapi.testclient import TestClient

from changedesk import memo, plan
from changedesk.app import app

client = TestClient(app)


def options(*changes):
    return {o["key"]: o for o in plan.analyse(list(changes))["options"]}


def test_baseline_keeps_every_committed_date():
    a = plan.analyse([])
    assert a["current"]["weeks_late"] == 0
    assert a["recommended"]["key"] == "move"


def test_late_sandbox_slips_billing_and_narrowing_recovers_most():
    o = options("sandbox")
    assert o["move"]["releases"][1]["weeks_late"] == 4
    assert o["narrow"]["releases"][1]["weeks_late"] == 2
    assert plan.analyse(["sandbox"])["recommended"]["key"] == "narrow"


def test_freeze_keeps_testing_out_of_the_frozen_weeks():
    r1 = options("freeze")["move"]["releases"][0]
    assert r1["build_done"] == 8 and r1["release_week"] == 14  # one test week, four frozen, one more


def test_releases_never_share_the_test_environment():
    rows = plan.analyse(["sandbox", "scope", "leave", "freeze"])["current"]["releases"]
    for first, second in itertools.pairwise(rows):
        assert second["test_start"] >= first["release_week"]


def test_estimate_at_completion_adds_up_and_added_scope_is_billed():
    m = options("scope")["move"]["money"]
    assert m["eac"] == m["spent"] + m["etc"]
    assert m["change_order"] == 60 * 170 + 220 * 190
    assert m["profit"] == m["contract"] + m["change_order"] - m["eac"]


def test_memo_check_rejects_invented_figures_and_missing_dates():
    f = memo.facts(plan.analyse(["sandbox"]), "narrow")
    good = memo.template(f)
    assert memo.problems(good, f) == []
    assert memo.problems(good + " This saves $12,000.", f) == ["12,000 is not a figure in this plan."]
    assert any("is missing" in p for p in memo.problems("All fine.", f))


def test_model_opening_may_not_state_figures_or_hide_lateness():
    f = memo.facts(plan.analyse(["sandbox"]), "narrow")
    assert memo.opening_problems("The R3 release absorbs the low priority work.", f) == []
    assert memo.opening_problems("It moves 4 weeks.", f)
    assert memo.opening_problems("No change for your users.", f)


def test_note_needs_a_named_reviewer():
    body = {"changes": ["sandbox"], "option": "narrow"}
    text = client.post("/api/memo", json=body).json()["text"]
    assert not client.post("/api/approve", json=body | {"text": text}).json()["approved"]
    assert client.post("/api/approve", json=body | {"text": text, "reviewer": "A. Lead"}).json()["approved"]


def test_readiness_lists_what_is_missing_then_says_go():
    base = {"release": "R1", "acceptance_owner": "a", "support_owner": "c", "tests_passed_pct": 97,
            "integration_test_passed": True, "rollback_rehearsed": True}
    assert client.post("/api/readiness", json=base).json()["missing"] == ["No one owns the launch decision."]
    assert client.post("/api/readiness", json=base | {"launch_owner": "b"}).json()["ready"]


def test_backlog_csv_follows_the_chosen_option():
    text = client.get("/api/backlog.csv", params={"option": "narrow", "change": "sandbox"}).text
    rows = {r["Issue key"]: r for r in csv.DictReader(io.StringIO(text))}
    assert rows["I-5"]["Fix Version"].startswith("R3")
    assert "I-5" not in rows["Q-2"]["Blocked by"]
