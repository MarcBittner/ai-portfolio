import pytest
from fastapi.testclient import TestClient

from inforce.library import NEXT_NOTICE
from inforce.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def test_sample_answers_match_the_library():
    s = client.get("/api/sample").json()
    assert len(s["answers"]) == 5
    r = client.post("/api/recheck", json={"notices": [], "answers": s["answers"]}).json()
    assert {x["state"] for x in r} == {"Still right"}


def test_publish_recheck_and_answer_again():
    s = client.get("/api/sample").json()
    p = client.post("/api/notices", json={"notices": [], "text": s["next_notice"]})
    assert p.status_code == 200 and [i["section"] for i in p.json()["items"]] == ["3.4", "4.1", "5.3"]
    states = {a["id"]: x["state"] for a, x in zip(s["answers"], client.post(
        "/api/recheck", json={"notices": [NEXT_NOTICE], "answers": s["answers"]}).json(), strict=True)}
    assert states == {1: "Still right", 2: "Out of date", 3: "Still right", 4: "Out of date", 5: "Still right"}


def test_the_same_notice_twice_is_refused():
    r = client.post("/api/notices", json={"notices": [NEXT_NOTICE], "text": NEXT_NOTICE})
    assert r.status_code == 422 and "already published" in r.json()["detail"]


@pytest.mark.parametrize("change", [{"question": ""}, {"question": "   "}, {"question": "x" * 2001}, {"program": "Hotels"},
                                    {"action_date": "2026-13-01"}, {"application_date": "2026-12-01"}])
def test_bad_case_is_refused_in_plain_words(change):
    body = {"notices": [], "question": "How long is a voucher valid?", "program": "Vouchers",
            "action_date": "2026-11-02", "application_date": None}
    r = client.post("/api/ask", json={**body, **change})
    assert r.status_code == 422 and isinstance(r.json()["detail"], str)


def test_release_check_counts():
    r = client.post("/api/release-check", json={"notices": []}).json()
    assert r["total"] == len(r["rows"]) and r["right"] == sum(x["result"] == "Right" for x in r["rows"])
    assert r["right"] == r["total"] and r["plain_right"] < r["right"]
    after = client.post("/api/release-check", json={"notices": [NEXT_NOTICE]}).json()
    # Taking the newest wording each time does not help either: it is wrong before a notice starts and after it ends.
    assert r["newest_right"] < r["right"]
    assert after["stale"] > 0 and after["right"] + after["stale"] == after["total"]


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


def test_a_question_that_grows_when_personal_data_is_replaced_can_be_checked_and_asked_again():
    body = {"notices": [], "question": ("voucher valid a@b.c " * 100)[:2000], "program": "Vouchers", "action_date": "2026-11-02"}
    a = client.post("/api/ask", json=body).json()
    assert len(a["question"]) > 2000
    r = client.post("/api/recheck", json={"notices": [], "answers": [{**a, "id": 1}]})
    assert r.status_code == 200 and r.json()[0]["state"] == "Still right"
    assert client.post("/api/ask", json={**body, "question": a["question"]}).status_code == 200


@pytest.mark.parametrize("start", ["0001-01-01", "9999-12-31"])
def test_a_notice_with_an_impossible_year_is_refused(start):
    text = ("NOTICE 2027-05\nIssued: 2027-01-01\nAmends section 4.1\nPrograms: all\n"
            f"Applies to: applications received on or after {start}\nUntil: 9999-12-31\nText: A voucher is valid.")
    r = client.post("/api/notices", json={"notices": [], "text": text})
    assert r.status_code == 422 and "Line 5" in r.json()["detail"]


def test_an_oversized_request_is_refused_before_it_is_read():
    r = client.post("/api/ask", content=b"x" * 2_000_001, headers={"content-type": "application/json"})
    assert r.status_code == 413 and "too large" in r.json()["detail"]
    r = client.post("/api/ask", content=iter([b"{}"]), headers={"content-type": "application/json"})
    assert r.status_code == 411
