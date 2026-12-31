import json

import pytest
from fastapi.testclient import TestClient

from dealjacket import check, guides, llm, model
from dealjacket.api import app
from dealjacket.data import AS_OF, BY_ID, CASES

client = TestClient(app)


def run(cid, **docs):
    c = BY_ID[cid]
    return check.check(c["app"], {**c["docs"], **docs}, AS_OF)


def ids(r):
    return {f["id"] for f in r["findings"]}


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["id"])
def test_each_deal_ends_where_it_says(case):
    assert run(case["id"])["outcome"] == case["expect"]


def test_findings_per_deal():
    assert ids(run("clean")) == set()
    assert ids(run("income")) == {"income"}
    assert ids(run("identity")) == {"identity", "address", "name-utility"}
    assert ids(run("stub")) == {"stub-math", "license-expired", "old-bill"}


def test_math_uses_the_pay_stub_not_the_higher_claim():
    m = run("income")["math"]
    assert m["income_used"] == m["income_from_stub"] == pytest.approx(2150 * 26 / 12, abs=0.01)
    assert check.payment(12000, 0, 60) == 200
    assert check.payment(20000, 6, 60) == pytest.approx(386.66, abs=0.01)


def test_missing_or_double_line_is_never_guessed():
    stub = BY_ID["clean"]["docs"]["paystub"]
    for bad in (stub.replace("Net pay: 1,788.00", ""), stub + "\nNet pay: 9.00", stub.replace("1,788.00", "lots")):
        r = run("clean", paystub=bad)
        assert "unread" in ids(r) and r["outcome"] == "ask"


def test_every_finding_cites_a_passage():
    for case in CASES:
        for f in run(case["id"])["findings"]:
            assert f["guide"], f["id"]


def test_retrieval_finds_the_right_passage_and_says_when_none_does():
    assert guides.search("How old can a utility bill be?", 1)[0]["id"] == "all-address"
    assert guides.search("maximum loan to value", 1, "B")[0]["id"] == "B-ltv"
    assert guides.search("do you lease helicopters") == []


def test_made_up_quote_is_rejected_and_changes_nothing():
    r = run("clean")
    notes = model.judge(BY_ID["clean"]["docs"], model.MADE_UP)
    assert [n["verdict"] for n in notes if n["field"] == "gross pay this period"] == ["rejected"]
    assert model.apply(r, notes)["outcome"] == "ready"


def test_model_disagreement_can_only_hold_a_deal():
    docs = BY_ID["clean"]["docs"]
    reply = {"gross_pay": {"value": "612.00", "quote": "Deductions: 612.00"}}
    assert model.judge(docs, reply)[0]["verdict"] == "rejected" or model.judge(docs, reply)[0]["verdict"] == "disagrees"
    r = model.apply(run("clean"), model.judge(docs, {"employer": {"value": "Pratt", "quote": "Name: Rosa Delgado"}}))
    assert r["outcome"] == "ready"
    two = {**docs, "paystub": docs["paystub"] + "\nEmployer: Other Co"}
    r = model.apply(run("clean"), model.judge(two, {"employer": {"value": "Other Co", "quote": "Employer: Other Co"}}))
    assert r["outcome"] == "ask" and "model-disagrees" in ids(r)


def test_live_model_reply_is_judged(monkeypatch):
    reply = {"gross_pay": {"value": "2,400.00", "quote": "Gross pay this period: 2,400.00"}}
    monkeypatch.setattr(llm, "chat", lambda *a, **k: {"text": json.dumps(reply), "tier": "t", "model": "m", "label": ""})
    info, notes = model.second_read(BY_ID["clean"]["docs"])
    assert info["used"] and notes[0]["verdict"] == "agrees"
    monkeypatch.setattr(llm, "chat", lambda *a, **k: {"text": "sorry", "tier": "t", "model": "m", "label": ""})
    assert model.second_read(BY_ID["clean"]["docs"])[0]["used"] is False


def body(cid="income", **app_changes):
    c = BY_ID[cid]
    return {"case": cid, "app": {**c["app"], **app_changes}, "docs": c["docs"]}


def test_api_check_and_log():
    r = client.post("/api/check", json=body()).json()
    assert r["outcome"] == "ask" and r["stips"] == ["Second recent pay stub or bank statements"]
    log = client.get("/api/log").json()
    assert log["recent"][0]["outcome"] == "ask" and {"rule": "income", "count": 1} in log["rules"]
    assert "Devon" not in json.dumps(log)


@pytest.mark.parametrize("field,value", [("ssn_last4", "12"), ("book_value", 0), ("term_months", 500),
                                         ("monthly_income", "lots"), ("dob", "1990-13-40"), ("price", "nan")])
def test_api_wrong_input_names_the_field(field, value):
    r = client.post("/api/check", json=body(**{field: value}))
    assert r.status_code == 422 and r.json()["detail"].startswith(f"app.{field}:")


def test_api_guides():
    assert client.get("/api/guides", params={"q": "utility bill age"}).json()["passages"]
    assert client.get("/api/guides", params={"q": " "}).status_code == 422
    assert client.get("/api/guides", params={"q": "x", "lender": "Z"}).status_code == 422
    assert client.get("/health").json()["status"] == "ok"
    assert "Deal jacket check" in client.get("/").text
