from fastapi.testclient import TestClient

from handoverdesk.api import app
from handoverdesk.content import CASES
from handoverdesk.engine import NEEDED, portfolio, rank, trial

RIGHT = {task: [ok for _, _, ok in case["drafts"]] for task, case in CASES.items()}
client = TestClient(app)


def test_agent_steps_up_only_after_enough_correct_reviews():
    calls = RIGHT["invoices"]
    assert trial("invoices", calls[: NEEDED - 1])["level"] == 0
    assert trial("invoices", calls)["level"] == 1


def test_one_approved_wrong_draft_blocks_the_step():
    result = trial("invoices", [True] * 8)
    assert result["level"] == 0 and result["missed"] == [2, 7]


def test_correcting_too_much_blocks_the_step():
    assert trial("invoices", [False] * 8)["level"] == 0


def test_high_cost_task_never_acts_alone():
    assert trial("collections", RIGHT["collections"])["level"] == 0


def test_unwritten_rule_ranks_last_until_written():
    assert rank()[-1]["key"] == "violations" and trial("violations", RIGHT["violations"])["level"] == 0
    assert rank({"violations": True})[-1]["key"] != "violations"
    assert trial("violations", RIGHT["violations"], {"violations": True})["level"] == 1


def test_portfolio_puts_the_falling_account_first():
    assert [r["flag"] for r in portfolio()] == ["at risk", "settling in", "ready to expand"]


def test_api_answers_and_hides_the_right_answers():
    start = client.get("/api/start").json()
    assert set(start["cases"]["invoices"]["drafts"][0]) == {"case", "draft"}
    body = {"customer": "pinecrest", "task": "invoices", "calls": RIGHT["invoices"]}
    assert "Agent now: acts" in client.post("/api/state", json=body).json()["note"]
    assert client.post("/api/state", json={**body, "task": "nope"}).status_code == 422
    assert client.post("/api/state", json={**body, "calls": [True] * 9}).status_code == 422
