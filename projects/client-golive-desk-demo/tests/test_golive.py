import json

from fastapi.testclient import TestClient

from golive import data, engine
from golive.api import app

client = TestClient(app)


def labelled() -> list[dict]:
    return [f | {"labels": f["labels"] + data.FIX_LABELS[f["name"]]} for f in data.FIELDS]


def run(fields, docs=data.DOCS) -> dict:
    r = client.post("/api/run", json={"fields": fields, "docs": docs})
    assert r.status_code == 200, r.text
    return r.json()


def test_first_setup_holds_and_configured_setup_goes():
    first = run(data.FIELDS)
    assert not first["go"] and first["percent"] < engine.PASS_MARK
    done = run(labelled())
    assert done["go"] and done["right"] == done["total"] == 20 and done["bad"] == 0


def test_a_value_the_document_does_not_state_stays_empty():
    letter = next(r for r in run(labelled())["rows"] if r["id"] == "scanned-letter")
    amount = next(c for c in letter["cells"] if c["field"] == "amount")
    assert amount["value"] == "" and amount["verdict"] == "correct"


def test_report_date_is_not_taken_for_loss_date():
    email = next(d for d in data.DOCS if d["id"] == "broker-email")
    assert engine.read(labelled(), email["text"])["loss_date"]["value"] == "2026-03-29"


def test_one_wrong_value_holds_even_above_the_bar():
    docs = [dict(d, expected=dict(d["expected"])) for d in data.DOCS]
    docs[0]["expected"]["adjuster"] = "Someone Else"
    result = run(labelled(), docs)
    assert result["percent"] == 100 and not result["go"]


def test_no_checked_answers_means_no_go():
    assert not run(labelled(), [{"id": "x", "title": "x", "text": "Claim Ref: A-1"}])["go"]


def check(answer, text="Claim Ref: CL-30001\nEstimate: $640\nInsured: Alex Morgan"):
    body = {"fields": labelled(), "doc": {"id": "o", "title": "o", "text": text}, "answer": answer}
    return client.post("/api/check", json=body)


def verdicts(answer: dict) -> dict:
    r = check("```json\n" + json.dumps(answer) + "\n```")
    assert r.status_code == 200, r.text
    return {c["field"]: c["verdict"] for c in r.json()["rows"][0]["cells"]}


def test_model_values_need_support():
    v = verdicts({
        "amount": {"value": "6400.00", "quote": "Estimate: $640"},
        "claim_number": {"value": "CL-30001", "quote": "Claim Ref: CL-30001"},
        "claimant": {"value": "Alex Morgan", "quote": "Claimant: Alex Morgan"},
        "policy_number": {"value": "CL-3000", "quote": "Claim Ref: CL-30001"},
        "loss_date": "2026-05-02",
    })
    assert v == {"amount": "unsupported", "claim_number": "read", "claimant": "unsupported", "policy_number": "unsupported",
                 "loss_date": "unsupported", "adjuster": "empty"}


def test_bad_input_names_the_field():
    assert check("not json").json()["detail"].startswith("answer:")
    assert check("[" * 5000).status_code == 422
    r = client.post("/api/run", json={"fields": [data.FIELDS[0]] * 2, "docs": data.DOCS})
    assert r.status_code == 422 and r.json()["detail"].startswith("fields:")
    assert client.post("/api/run", content=b"x" * 300_000).status_code == 413


def test_dates_and_money():
    assert engine.normalise("date", "02/30/2026") == ""
    assert engine.normalise("money", "USD 12,400") == "12400.00"
    assert engine.normalise("money", "about $900") == ""


def test_runbook_states_decision_and_open_items():
    text = client.post("/api/runbook", json={"fields": data.FIELDS, "docs": data.DOCS}).text
    assert "Decision: HOLD" in text and "claimant is missed" in text
    assert "Decision: GO" in client.post("/api/runbook", json={"fields": labelled(), "docs": data.DOCS}).text


def test_page_and_health():
    assert "Client go-live desk" in client.get("/").text
    assert client.get("/health").json() == {"ok": True}
    assert client.get("/app.js").status_code == 200
