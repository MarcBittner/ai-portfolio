from fastapi.testclient import TestClient

from notecheck.api import app, parse_draft
from notecheck.data import VISITS

c = TestClient(app)


def body(**kw):
    v = VISITS["sugar"]
    return {"turns": v["turns"], "lines": [dict(x) for x in v["note"]], **kw}


def test_server_refuses_to_sign_an_unresolved_note():
    r = c.post("/api/sign", json=body(signer="Dr. Sample"))
    assert r.status_code == 409
    assert "line 5" in r.json()["detail"] and "numbness" in r.json()["detail"]


def test_sign_after_fix():
    b = body(signer="Dr. Sample")
    b["lines"][4]["text"] = "Foot exam next visit, follow up in 3 months."
    b["lines"].append({"section": "S", "text": "Toes numb at night."})
    r = c.post("/api/sign", json=b)
    assert r.status_code == 200, r.text
    assert r.json()["fhir"]["resourceType"] == "DocumentReference"
    assert [x["code"] for x in r.json()["codes"]] == ["E11.9"]


def test_bad_input_names_the_field():
    r = c.post("/api/check", json={"turns": [], "lines": [{"section": "S", "text": "x"}]})
    assert r.status_code == 422 and "turns" in r.text


def test_draft_without_model_says_so():
    assert c.post("/api/draft", json={"turns": VISITS["sugar"]["turns"]}).status_code == 503


def test_draft_lines_are_parsed():
    assert parse_draft("Here you go\nS: Cough.\n- A: Bronchitis.") == [
        {"section": "S", "text": "Cough."}, {"section": "A", "text": "Bronchitis."}]


def test_a_draft_on_one_line_is_split_so_each_claim_is_checked():
    got = parse_draft("S: Cough for ten days. No fever. A: Bronchitis.")
    assert [(x["section"], x["text"]) for x in got] == [
        ("S", "Cough for ten days."), ("S", "No fever."), ("A", "Bronchitis.")]


def test_page_and_health():
    assert c.get("/health").json() == {"ok": True}
    assert "invented" in c.get("/").text
