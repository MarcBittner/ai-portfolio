from datetime import date

from fastapi.testclient import TestClient

from desk import chores, model, sample
from desk.main import app

client = TestClient(app)
BASE = {"note": sample.NOTE, "note_date": sample.NOTE_DATE}


def plan(**extra):
    return client.post("/api/plan", json={**BASE, **extra}).json()


def by_title(result, word):
    return next(i for i in result["items"] if word in i["title"].lower())


def test_note_becomes_cited_items():
    r = plan()
    deck = by_title(r, "deck")
    assert (deck["owner"], deck["due"]) == ("Nadia", "2027-01-07")
    assert deck["source"] in sample.NOTE
    assert by_title(r, "laptops")["due"] == "2027-01-11"
    dash = by_title(r, "dashboard")
    assert (dash["owner"], dash["waiting_on"]) == ("Priya", "Owen")
    assert by_title(r, "vendor")["owner"] == ""
    assert by_title(r, "clinic")["owner"] == "You"
    assert "Morale felt good after the holiday." in r["not_work"]
    assert len(r["items"]) + len(r["not_work"]) == 12


def test_bottlenecks():
    kinds = {b["kind"] for b in plan()["bottlenecks"]}
    assert {"No owner", "Waiting", "Overloaded"} <= kinds


def test_only_approved_messages_leave_and_a_change_withdraws_approval():
    assert client.post("/api/export.json", json=BASE).json() == {"messages": []}
    owen = next(m for m in plan()["messages"] if m["owner"] == "Owen")
    approved = {"Owen": owen["stamp"]}
    sent = client.post("/api/export.json", json={**BASE, "approved": approved}).json()["messages"]
    assert [m["to"] for m in sent] == ["Owen"]
    export_id = by_title(plan(), "export")["id"]
    moved = {**BASE, "approved": approved, "edits": {export_id: {"due": "2027-01-08"}}}
    assert client.post("/api/export.json", json=moved).json() == {"messages": []}


def test_model_task_without_a_real_quote_is_refused():
    reply = (
        '[{"task":"Book room","quote":"book the room for the offsite"},'
        '{"task":"Wire money","quote":"send the payment to the new account"}]'
    )
    got = model.check(reply, sample.NOTE, [])
    assert [k["task"] for k in got["kept"]] == ["Book room"]
    assert [k["task"] for k in got["refused"]] == ["Wire money"]
    assert model.check("sure, here you go", sample.NOTE, [])["ok"] is False


def test_chores_ranked_by_payback():
    ranked = chores.rank(sample.CHORES)
    weeks = [c["payback_weeks"] for c in ranked]
    assert weeks == sorted(weeks)
    assert ranked[0]["name"] == "Copy call notes into the tracker"
    assert chores.rank([{**sample.CHORES[0], "per_week": 0}])[0]["payback_weeks"] is None


def test_bad_input_names_the_field():
    res = client.post("/api/plan", json={"note": "x", "note_date": "soon"})
    assert res.status_code == 422 and res.json()["error"].startswith("note_date:")


def test_csv_cells_cannot_run_as_formulas():
    res = client.post("/api/export.csv", json={"note": "=HYPERLINK(1) Sam to send it today", "note_date": sample.NOTE_DATE})
    assert "\n'=HYPERLINK" in res.text


def test_dates_in_words():
    from desk.reader import read_due

    monday = date(2027, 1, 4)
    assert read_due("by next Tuesday", monday)[0] == date(2027, 1, 12)
    assert read_due("on Dec 30", monday)[0] == date(2027, 12, 30)
    assert read_due("end of month", monday)[0] == date(2027, 1, 31)
    assert read_due("Feb 30", monday)[0] is None
