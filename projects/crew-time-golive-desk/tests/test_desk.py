from fastapi.testclient import TestClient

from golive import core, data
from golive.api import app

client = TestClient(app)
MAPPING = {**data.SUGGESTED, "Phase": "cost_code"}


def test_daily_overtime_is_not_counted_twice():
    assert core.split_hours([10, 10, 9.5, 8, 6], daily=False) == (40.0, 3.5)
    assert core.split_hours([10, 10, 9.5, 8, 6], daily=True) == (38.0, 5.5)
    assert core.split_hours([9, 9, 9, 9, 9], daily=True) == (40.0, 5.0)


def test_missing_mapping_blocks_then_the_full_one_finds_the_dirty_rows():
    client.post("/api/reset")
    wrong = client.post("/api/check", json={"mapping": data.SUGGESTED}).json()
    assert wrong["issues"] and not wrong["ready"]
    found = client.post("/api/check", json={"mapping": MAPPING}).json()["issues"]
    assert sorted(i["field"] for i in found) == ["cost_code", "cost_code", "employee_id", "rate", "rate"]


def test_fixing_every_issue_allows_go_live():
    client.post("/api/reset")
    assert client.post("/api/step", json={"step": "payroll"}).status_code == 409
    issues = client.post("/api/check", json={"mapping": MAPPING}).json()["issues"]
    for i in issues:
        client.post("/api/fix", json={"row": i["row"], "column": i["column"], "value": i["suggestion"]})
    client.post("/api/step", json={"step": "payroll"})
    assert client.post("/api/step", json={"step": "training"}).json()["ready"]


def test_published_article_answers_the_question_that_was_escalated():
    client.post("/api/reset")
    for ticket in client.get("/api/state").json()["tickets"]:
        question = {"question": ticket["question"]}
        before = client.post("/api/ask", json=question).json()["article"]
        assert client.post(f"/api/tickets/{ticket['id']}/publish").status_code == 409
        client.post(f"/api/tickets/{ticket['id']}/resolve", json={"option": ticket["options"][0]["id"]})
        client.post(f"/api/tickets/{ticket['id']}/publish")
        after = client.post("/api/ask", json=question).json()["article"]
        assert after and after != before
    assert len(client.get("/api/state").json()["feedback"]) == 3


def test_page_and_health():
    assert client.get("/health").json() == {"ok": True}
    assert "go-live desk" in client.get("/").text
