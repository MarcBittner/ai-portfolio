from fastapi.testclient import TestClient

from release_desk.api import app
from release_desk.checks import check
from release_desk.data import CLEAN, DRAFTS
from release_desk.measure import evaluate, payback

client = TestClient(app)


def approve(text, fund="income", approver="Sam"):
    return client.post("/api/approve", json={"fund": fund, "text": text, "approver": approver})


def test_bad_draft_is_held_and_cannot_be_approved():
    rules = {f["rule"] for f in check("income", DRAFTS[0]["text"])}
    assert {"wrong figure", "uncited figure", "promise", "missing warning", "one period only", "undated figures"} <= rules
    assert approve(DRAFTS[0]["text"]).status_code == 409


def test_send_needs_the_approval_of_this_exact_text():
    stamp = approve(CLEAN).json()["stamp"]
    body = {"fund": "income", "text": CLEAN, "approver": "Sam", "stamp": stamp}
    assert client.post("/api/send", json=body).json() == {"sent": 6, "skipped": 2, "approver": "Sam"}
    edited = client.post("/api/send", json=body | {"text": CLEAN + " More."})
    assert edited.status_code == 409 and "Nothing was sent" in edited.json()["error"]


def test_professional_only_fund_skips_retail_and_unconsented():
    out = client.post("/api/check", json={"fund": "infra", "text": "Hello"}).json()["audience"]
    assert [c["id"] for c in out["send"]] == ["C01", "C02", "C03", "C05"]


def test_wrong_input_names_the_field():
    assert approve(CLEAN, approver=" ").json()["error"].startswith("approver:")
    assert approve("").json()["error"].startswith("text:")
    assert client.post("/api/check", json={"fund": "x", "text": "a"}).json()["error"].startswith("fund:")


def test_second_release_catches_more_and_still_names_its_miss():
    first, second = evaluate(1), evaluate(2)
    assert sum(r["right"] for r in second["rows"]) > sum(r["right"] for r in first["rows"])
    assert [r["label"] for r in second["rows"] if not r["right"]] == ["Promise in other words"]


def test_payback_says_no_when_review_eats_the_saving():
    assert payback(200, 1, 1, 0.02, 2)["verdict"] == "say no"
    assert payback(300, 25, 6, 0.06, 3)["verdict"] == "build first"


def test_page_and_health():
    assert client.get("/health").status_code == 200
    assert "Fund content release desk" in client.get("/").text
