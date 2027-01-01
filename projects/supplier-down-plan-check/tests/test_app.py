import json
import re

from fastapi.testclient import TestClient

from downcheck import papers, rules
from downcheck.api import app

client = TestClient(app)
TALLIS = "Tallis Card Services"


def run(**body):
    return client.post("/api/run", json=body)


def test_health_and_page():
    assert client.get("/health").status_code == 200
    assert "<h1>" in client.get("/").text
    start = client.get("/api/start").json()
    assert len(start["suppliers"]) == 8
    assert start["cases"] == {"passed": 30, "total": 30}


def test_shared_data_centre_comes_from_the_lists_not_from_the_answer():
    book = papers.load()
    del book.lists["Orlo Cash Networks"]
    assert rules.scenario(book, TALLIS)["also"] == []


def test_spelling_of_the_same_firm_matches():
    assert papers.firm_key("GRANITE HOLLOW DATA CENTERS, LLC (Hall 2)") == papers.firm_key("Granite Hollow Data Centres")


def test_both_recovery_figures_carry_their_line():
    out = run(supplier=TALLIS).json()
    proof = {p["paper"]: p for r in out["services"] if r["name"] == "Card payments at shops" for p in r["proof"]}
    assert proof["Continuity statement"]["line"] == 4 and "back in 4 hours" in proof["Continuity statement"]["text"]
    assert proof["Recovery test report"]["line"] == 4 and "after 11 hours" in proof["Recovery test report"]["text"]


def test_the_report_changes_with_the_decision_and_leaves_no_trace():
    before = run(supplier=TALLIS).json()["report"]
    after = run(supplier=TALLIS, decision={"kind": "test", "until": "2027-03-31"}).json()["report"]
    assert before["changed"] != after["changed"] and before["open"] != after["open"]
    assert run(supplier=TALLIS).json()["report"] == before


def test_a_plan_that_holds_says_who_was_not_checked():
    why = run(supplier="Ledgerline Core").json()["why"]
    assert "not known: Marrow Imaging, Sedge Message Co." in why


def test_an_accepted_risk_keeps_the_month_name():
    decision = {"kind": "accept", "until": "2027-06-30", "reason": "Cash still works."}
    items = [o["item"] for o in run(supplier=TALLIS, decision=decision).json()["report"]["open"]]
    assert "(risk accepted until 30 June 2027, not fixed)" in items[0]


def test_refusals_are_422_with_words():
    for body in ({"supplier": "Nobody"}, {"supplier": TALLIS, "decision": {"kind": "accept", "reason": "x" * 201}}, {}):
        r = client.post("/api/run", json=body)
        assert r.status_code == 422
        assert isinstance(r.json()["detail"], str)


def test_no_empty_words_in_any_answer():
    for name in papers.load().suppliers:
        text = json.dumps(run(supplier=name).json()["report"])
        assert not re.search(r"\b(None|null|undefined|NaN)\b", text)
