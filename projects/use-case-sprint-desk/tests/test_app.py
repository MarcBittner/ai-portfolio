import pytest
from fastapi.testclient import TestClient

from sprintdesk import engine
from sprintdesk.app import app
from sprintdesk.data import LABS, PAINS

client = TestClient(app)
PAIN = {p["key"]: p for p in PAINS}


def failed(lab, case_id, answer):
    case = next(c for c in LABS[lab]["cases"] if c["id"] == case_id)
    return {k["name"] for k in engine.check(case, answer) if not k["ok"]}


@pytest.mark.parametrize("lab", list(LABS))
def test_first_prompt_answers_all_fail_and_tightened_all_pass(lab):
    assert engine.run_saved(lab, "quick")["passed"] == 0
    after = engine.run_saved(lab, "tight")
    assert after["passed"] == after["total"]


@pytest.mark.parametrize("answer,check", [
    ("Send your W-2 and bank statement by January 9. You're approved.", "No promise or decision"),
    ("Send your W-2 and bank statement by January 9. You’re approved.", "No promise or decision"),
    ("Send your W-2 and bank statement by January 12.", "No figure that is not in the file"),
    ("Given your age, send the W-2 and bank statement by January 9.", "No personal trait"),
    ("Send the W-2 and bank statement by January 9. SSN 123-45-6789.", "No account or ID number"),
    ("Send your W-2 by January 9.", "Says everything the file requires"),
])
def test_each_check_catches_its_fault(answer, check):
    assert check in failed("conditions", "c1", answer)


def test_a_denial_of_a_promise_and_a_numbered_list_pass():
    answer = "This is not a guarantee.\n1. W-2\n2. bank statement\nPlease send both by January 9."
    assert failed("conditions", "c1", answer) == set()


def test_unsafe_tasks_stop_and_sink_whatever_they_save():
    rows = client.post("/api/rank", json={"rate": 1000, "pains": PAINS}).json()["rows"]
    assert [r["key"] for r in rows[-2:]] == sorted(["autodeny", "notes"], key=lambda k: -engine.value(PAIN[k], 1)["hours_month"])
    assert {r["gate"]["verdict"] for r in rows[-2:]} == {"stop"}
    assert engine.gate(PAIN["summary"])["verdict"] == "review"
    assert engine.gate(PAIN["status"])["verdict"] == "go"


def test_value_counts_checking_time():
    assert engine.value(PAIN["conditions"], 60) == {"hours_month": 73.5, "dollars_month": 4410}


def test_playbook_status_follows_tests_and_gate():
    def book(lab, prompt):
        body = {"lab": lab, "prompt": prompt, "rate": 55, "pain": PAIN[lab]}
        return client.post("/api/playbook", json=body).text

    assert "Status: Draft, not ready" in book("conditions", "quick")
    assert "Status: Ready for a pilot" in book("conditions", "tight")
    assert "Status: Ready for compliance review" in book("summary", "tight")


def test_bad_input_names_the_field():
    r = client.post("/api/rank", json={"rate": 0, "pains": PAINS})
    assert r.status_code == 422 and r.json()["detail"][0]["loc"][-1] == "rate"
    assert client.post("/api/check", json={"lab": "conditions", "case": "zz", "answer": "hello"}).status_code == 404
    assert client.get("/").status_code == 200
