from fastapi.testclient import TestClient

from hpct import data, engine
from hpct.api import app

client = TestClient(app)


def _get(program, key, ident):
    return next(x for x in program[key] if x["id"] == ident)


def test_every_mapped_control_exists():
    assert all(c in data.CONTROLS for e in data.EVIDENCE for c in e["controls"])
    assert all(c in data.CONTROLS for q in data.QUESTIONS for c in q["controls"])


def test_one_evidence_item_moves_two_frameworks_and_an_answer():
    before = engine.evaluate_program({})
    after = engine.evaluate_program({"EV-04": "recollected"})
    assert _get(before, "answers", "Q5")["verdict"] == "No"
    assert _get(after, "answers", "Q5")["verdict"] == "Yes"
    moved = [b["name"] for b, a in zip(before["frameworks"], after["frameworks"], strict=True) if a["met"] > b["met"]]
    assert moved == ["SOC 2", "PCI DSS 4.0"]


def test_expiring_mfa_breaks_three_frameworks():
    before = engine.evaluate_program({})["frameworks"]
    after = engine.evaluate_program({"EV-02": "expired"})["frameworks"]
    assert all(a["met"] < b["met"] for a, b in zip(after, before, strict=True))


def test_control_without_evidence_is_never_met():
    program = engine.evaluate_program({e["id"]: "recollected" for e in data.EVIDENCE})
    assert _get(program, "controls", "pci-643")["status"] == "no evidence"
    assert _get(program, "answers", "Q9")["verdict"] == "No"


def test_card_storage_question_answers_no_when_supported():
    a = _get(engine.evaluate_program({}), "answers", "Q1")
    assert a["verdict"] == "No" and a["send"]


def test_draft_checks():
    a = _get(engine.evaluate_program({}), "answers", "Q4")
    assert engine.verify_draft("All public endpoints require TLS 1.2 or higher [EV-03].", a)[0]
    assert not engine.verify_draft("All endpoints require TLS 1.3 [EV-03].", a)[0]
    assert not engine.verify_draft("We require TLS 1.2 [EV-02].", a)[0]
    assert not engine.verify_draft("We are PCI certified and require TLS 1.2 [EV-03].", a)[0]
    gap = _get(engine.evaluate_program({}), "answers", "Q5")
    assert not engine.verify_draft("Yes, we scan externally [EV-04].", gap)[0]


def test_vendor_findings():
    vendors = {v["name"]: v for v in engine.evaluate_program({})["vendors"]}
    assert vendors["Payment processor"]["risk"] == "low"
    assert vendors["Language model API"]["risk"] == "high"
    assert vendors["Review-collection widget"]["risk"] == "high"


def test_eval_gate():
    classes = engine.run_eval()["classes"]
    assert all(c["right"] == c["total"] for c in classes), engine.run_eval()["misses"]


def test_api():
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/").status_code == 200
    assert client.post("/api/program", json={}).json()["frameworks"]
    assert client.post("/api/ask", json={"question": "Do you hold an ISO 27001 certificate?"}).json()["escalated"]
    assert client.post("/api/draft", json={"id": "Q4"}).json()["used"] is False
    assert client.post("/api/draft", json={"id": "Q99"}).status_code == 404
