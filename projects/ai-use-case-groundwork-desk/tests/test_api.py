import pytest
from fastapi.testclient import TestClient

from groundwork.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def book():
    return client.get("/api/sample").json()["workbook"]


def planned(wb):
    r = client.post("/api/plan", json=wb)
    assert r.status_code == 200, r.text
    p = r.json()
    return p, {x["id"]: x for x in p["requests"]}


def records(wb):
    return next(a for a in wb["agreements"] if a["name"] == "Medical records")


def read_amendment(wb):
    deal = records(wb)
    reading = client.post("/api/agreements/read", json={"text": deal["text"]}).json()
    deal["answers"] = {u: {k: a[k] for k in ("status", "clause", "weeks")} for u, a in reading["answers"].items()}
    deal["unread"] = False
    return reading


def test_the_guided_path():
    wb = book()
    before, rows = planned(wb)
    assert rows["R1"]["verdict"] == "blocked" and "Medical records" in rows["R1"]["why"]
    assert len(before["baseline"]["finished"]) == 3 and sum(r["verdict"] == "promise" for r in rows.values()) == 6

    reading = read_amendment(wb)
    assert reading["source"] == "rules" and reading["answers"]["hosted"]["weeks"] == 4  # 20 business days
    after, rows = planned(wb)
    assert rows["R1"]["verdict"] == "promise"
    assert rows["R5"]["verdict"] == rows["R8"]["verdict"] == "displaced"
    stream = next(g for g in after["in_progress"] if g["id"] == "G9")
    assert not stream["needed"] and stream["cost"] > 0

    def hire(p):
        return next(x for x in p["levers"] if x["key"] == "role:ML engineer")["net"]

    assert hire(before) < 0 < hire(after)

    next(r for r in wb["requests"] if r["id"] == "R5")["choice"] = "pin"
    pinned, rows = planned(wb)
    assert rows["R5"]["verdict"] == "promise" and rows["R2"]["verdict"] == "displaced"
    assert pinned["advice_value"] == after["value"] > pinned["value"]


def test_an_answer_looser_than_the_agreement_needs_a_reason():
    wb = book()
    read_amendment(wb)
    records(wb)["answers"]["train"] = {"status": "allowed", "clause": "", "weeks": 0}
    r = client.post("/api/plan", json=wb)
    assert r.status_code == 422 and "Medical records" in r.json()["errors"][0]
    records(wb)["answers"]["train"]["reason"] = "Counsel confirmed an exception on file."
    p, _ = planned(wb)
    assert "Counsel confirmed" in p["note"]


def test_the_note_matches_the_plan():
    p, rows = planned(book())
    text = p["note"]
    assert "6 of 8" in text and f"${p['value']:,}" in text
    assert "Rebuild the legacy dashboard cube" in text.split("Stop")[1]
    aim = text.split("Aim for")[1].split("\n\n")[0]
    assert "Readmission risk" in aim and not rows["R2"]["firm"]


def test_wrong_input_gets_sentences_not_a_stack_trace():
    wb = book()
    wb["groundwork"][0]["weeks"] = 0
    r = client.post("/api/plan", json=wb)
    assert r.status_code == 422 and "weeks" in r.json()["errors"][0]
    assert client.post("/api/plan", content=b"{", headers={"content-type": "application/json"}).status_code == 422
    assert client.post("/api/agreements/read", json={"text": "short"}).status_code == 422
    assert client.post("/api/plan", content=b"x" * 700_000).status_code == 413


def test_visitors_do_not_share_anything():
    mine = book()
    mine["team"] = [dict(r, people=0) for r in mine["team"]]
    assert planned(mine)[0]["value"] == 0
    assert planned(book())[0]["value"] > 0


def test_tables_go_out_and_come_back():
    wb = book()
    s = client.post("/api/tables/export", json=wb).json()
    back = client.post("/api/tables/import", json=s | {"agreements": wb["agreements"]})
    assert back.status_code == 200 and back.json()["workbook"] == wb
    s["requests"] = s["requests"].replace("G4; G5; G6", "G4; G99")
    assert "G99" in client.post("/api/tables/import", json=s | {"agreements": wb["agreements"]}).json()["errors"][0]
