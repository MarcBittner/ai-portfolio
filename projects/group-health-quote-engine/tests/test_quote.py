from fastapi.testclient import TestClient

from quote_engine import data, engine, evaluate, llm, note
from quote_engine.api import app

client = TestClient(app)
BAKERY = data.SAMPLES["bakery"]["census"]


def test_eval_gate():
    assert evaluate.evaluate()["passed"]


def test_totals_reconcile_with_member_lines():
    q = engine.quote(BAKERY)
    lines = sum(float(m["premium"]) for row in q["detail"] for m in row["members"])
    assert engine.money(engine.Decimal(f"{lines:.2f}")) == note.chosen(q)["monthly"]


def test_only_three_children_under_21_are_charged():
    q = engine.quote(BAKERY)
    kids = [m for m in next(r for r in q["detail"] if r["employee"] == "E09")["members"] if m["relation"] == "child"]
    assert [m["premium"] == "0.00" for m in kids] == [False, False, False, True]


def test_same_input_same_quote_id_and_a_change_moves_it():
    assert engine.quote(BAKERY)["quote_id"] == engine.quote(BAKERY)["quote_id"]
    assert engine.quote(BAKERY, 80)["quote_id"] != engine.quote(BAKERY, 70)["quote_id"]


def test_messy_census_names_every_problem_and_cannot_be_released():
    text = data.SAMPLES["messy"]["census"]
    q = engine.quote(text)
    holds = " ".join(q["holds"])
    for expected in ("age is missing", "outside the rated areas", "cannot be covered as a child", "appears twice", "thirty"):
        assert expected in holds
    assert not engine.release(text, 70, "silver", "Sam")["released"]
    assert note.draft(q)["blocked"]


def test_hostile_values_become_issues_not_errors():
    for bad in ("a,enrolled,²,78701,,", "a,enrolled," + "9" * 5000 + ",78701,,", "a,enrolled", ",,,,,"):
        assert engine.quote(data.H + bad)["status"] == "held"


def test_release_needs_a_person():
    assert not engine.release(BAKERY, 70, "silver", "  ")["released"]
    assert engine.release(BAKERY, 70, "silver", "Sam")["record"]["approved_by"] == "Sam"


def test_estimate_deductible_coinsurance_copay_and_cap():
    # 200 of deductible left, then 30% of 1,000
    assert engine.estimate("silver", "mri", 2800)["you_pay"] == "$500.00"
    assert engine.estimate("silver", "primary", 0)["you_pay"] == "$35.00"
    assert engine.estimate("silver", "er", 6900)["you_pay"] == "$100.00"
    assert engine.estimate("gold", "er", 5000)["you_pay"] == "$0.00"


def test_model_draft_with_a_made_up_number_is_replaced(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("Silver PPO is $1.00 a month.", "free", "stub"))
    out = note.draft(engine.quote(BAKERY))
    assert out["rejected"]["problems"] and "template" in out["source"]
    assert "$1.00" not in out["opening"] + out["figures"]


def test_clean_model_opening_is_kept_and_figures_come_from_code(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("Happy to help with the bakery.", "free", "stub"))
    q = engine.quote(BAKERY)
    out = note.draft(q, "A bakery.")
    assert out["opening"] == "Happy to help with the bakery." and not out["rejected"]
    assert note.chosen(q)["monthly"] in out["figures"]


def test_api():
    assert client.get("/health").status_code == 200
    assert client.get("/").status_code == 200
    body = {"census": BAKERY, "contribution": 70, "plan": "silver"}
    assert client.post("/api/quote", json=body).json()["status"] == "ready"
    assert client.post("/api/note/tampered", json=body).json()["problems"]
    assert client.post("/api/quote", json={**body, "plan": "platinum"}).status_code == 422
