from fastapi.testclient import TestClient

from refpack import api, draft, graph

client = TestClient(api.app)


def ask(packet, field, **kw):
    r = client.post("/api/ask", json={"packet": packet, "field": field, **kw})
    assert r.status_code == 200
    return r.json()


def test_newest_page_wins_over_the_old_medication_list():
    r = ask("a", "thinner")
    assert (r["value"], r["cite"]) == ("apixaban", "p3.2")
    assert r["review"]
    assert [s["step"] for s in r["spans"]] == ["index", "retrieve", "extract", "verify", "gate"]


def test_without_ocr_repair_and_dates_answers_go_wrong_and_say_where():
    ev = graph.evaluate(mode="words", ocr=False, dated=False)
    assert {"retrieval", "extraction"} <= {r["lost_at"] for r in ev["rows"]}


def test_default_settings_answer_every_labelled_question():
    ev = client.post("/api/eval", json={}).json()
    assert [r for r in ev["rows"] if r["lost_at"]] == []
    assert ev["total"] == 16


def test_family_history_is_not_the_patients_allergy():
    assert ask("a", "allergy", dated=False, k=8)["value"] != "mother"
    assert graph._value("allergy", "Family history: mother had penicillin allergy and a stroke.") == ""


def test_missing_answer_goes_to_a_clinician():
    gone = graph.run("b", "member", ocr=False, mode="words")
    assert gone["value"] is None and gone["review"]


def test_added_page_is_read():
    assert ask("a", "smoking", extra="Tobacco: current smoker again.")["value"] == "current"


def test_bad_input_names_the_field():
    assert client.post("/api/ask", json={"packet": "z", "field": "a1c"}).json()["detail"] == "packet: unknown"
    assert client.post("/api/ask", json={"packet": "a", "field": "a1c", "k": 99}).status_code == 422


def _model(text):
    return lambda *a, **k: {"text": text, "tier": "local", "label": "m", "model": "m", "ms": 1}


def test_model_sentence_with_a_drug_the_line_lacks_is_held():
    r = graph.run("a", "thinner")
    good = draft.draft("a", "thinner", r, "", "v", _model("The patient is on apixaban 5 mg twice daily [p3.2]."))
    bad = draft.draft("a", "thinner", r, "", "v", _model("The patient is on rivaroxaban 20 mg daily [p3.2]."))
    assert good["held"] == ""
    dated = draft.draft("a", "thinner", r, "", "v", _model("(2026-11-10) Start apixaban 5 mg twice daily [p3.2]."))
    assert dated["held"] == ""
    assert "rivaroxaban" in bad["held"] and "20" in bad["held"]
    assert draft.draft("a", "thinner", r, "", "v", _model("Apixaban."))["held"] == "it cites no retrieved line"
