from suitresponse.cases import REFUSE_QUESTION


def post(client, text, **kw):
    r = client.post("/api/cases", json={"text": text, **kw})
    assert r.status_code == 200, r.text
    return r.json()


def test_health_and_page(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "Debt lawsuit response assistant" in client.get("/").text


def test_guided_cases(client):
    g = client.get("/api/guided").json()
    assert [c["key"] for c in g["cases"]] == ["clean", "messy"] and g["refuse_question"]


def test_offline_analysis_is_labelled_template(client, clean):
    c = post(client, clean)
    assert c["narration"]["source"] == "template" and c["narration"]["model"]["tier"] == "offline"
    assert c["deadline"]["date"] == "2027-01-04"


def test_model_narration_is_kept_when_it_checks_out(client, clean, fake_model):
    fake_model["reply"] = "The claim is $3,418.62, due January 4, 2027. [D-SOL]"
    n = post(client, clean)["narration"]
    assert n["source"] == "model" and not n["overridden"]


def test_drifting_model_is_overridden(client, clean, fake_model):
    fake_model["reply"] = "The claim is $9,999.00, due January 4, 2027."
    n = post(client, clean)["narration"]
    assert n["source"] == "template" and n["overridden"] and n["drift"][0]["said"] == "$9,999.00"
    assert n["raw"].startswith("The claim is $9,999")


def test_simulated_bad_output(client, clean):
    n = post(client, clean, simulate_bad_model=True)["narration"]
    assert n["overridden"] and "D-ESTOPPEL-9" in n["dropped_ids"] and n["model"]["tier"] == "scripted"


def test_override_persists_changes_facts_and_is_audited(client, messy):
    c = post(client, messy)
    cid = c["id"]
    assert c["fields"]["amount"]["value"] == "1950.00"
    r = client.post(
        f"/api/cases/{cid}/override",
        json={"field": "amount", "value": "$2,762.40", "reason": "adds up from the letter"},
    )
    assert r.status_code == 200
    again = client.get(f"/api/cases/{cid}").json()
    f = again["fields"]["amount"]
    assert f["value"] == "2762.40" and f["method"] == "reviewer" and f["confidence"] == 1.0
    assert again["overrides"][0]["old"] == "1950.00" and "$2,762.40" in again["draft"]
    assert any(e["action"] == "override" and "adds up" in e["detail"] for e in client.get("/api/audit").json())
    assert again["narration"]["source"] == "template"


def test_override_validation(client, clean):
    cid = post(client, clean)["id"]
    url = f"/api/cases/{cid}/override"
    assert client.post(url, json={"field": "amount", "value": "abc", "reason": "x"}).status_code == 422
    assert client.post(url, json={"field": "amount", "value": "5", "reason": " "}).status_code == 422
    assert client.post(url, json={"field": "court", "value": "x", "reason": "x"}).status_code == 422
    assert client.post(url, json={"field": "served_date", "value": "soon", "reason": "x"}).status_code == 422
    assert (
        client.post("/api/cases/999/override", json={"field": "amount", "value": "5", "reason": "x"}).status_code == 404
    )


def test_override_changes_the_deadline(client, clean):
    cid = post(client, clean)["id"]
    r = client.post(
        f"/api/cases/{cid}/override",
        json={"field": "served_date", "value": "2026-12-04", "reason": "proof of service says the 4th"},
    )
    assert r.json()["deadline"]["date"] == "2027-01-04" and r.json()["fields"]["served_date"]["value"] == "2026-12-04"
    r = client.post(f"/api/cases/{cid}/override", json={"field": "service_method", "value": "mail", "reason": "mail"})
    assert r.json()["deadline"]["days"] == 35


def test_escalated_case_needs_a_note_to_approve(client, messy):
    cid = post(client, messy)["id"]
    r = client.post(f"/api/cases/{cid}/approve", json={"reviewer": "rev", "note": ""})
    assert r.status_code == 409
    r = client.post(f"/api/cases/{cid}/approve", json={"reviewer": "rev", "note": "checked against the paper copy"})
    assert r.status_code == 200
    ap = r.json()["approval"]
    assert ap["actor"] == "rev" and '"filed": false' in ap["detail"] and "reminders" in ap["detail"]


def test_clean_case_approves_without_note(client, clean):
    cid = post(client, clean)["id"]
    assert client.post(f"/api/cases/{cid}/approve", json={}).status_code == 200


def test_refusal_happens_before_any_model_call(client, clean, monkeypatch):
    from suitresponse import llm

    def boom(*a, **k):
        raise AssertionError("model called")

    monkeypatch.setattr(llm, "complete", boom)
    r = client.post("/api/ask", json={"question": REFUSE_QUESTION}).json()
    assert r["refused"] and r["model_called"] is False
    log = client.get("/api/audit").json()
    assert log[-1]["action"] == "refused"


def test_questions_are_answered_from_code_or_escalated(client, clean):
    cid = post(client, clean)["id"]
    a = client.post("/api/ask", json={"case_id": cid, "question": "When is my answer due?"}).json()
    assert "January 4, 2027" in a["message"] and not a["escalated"]
    b = client.post("/api/ask", json={"case_id": cid, "question": "What colour is the judge's robe?"}).json()
    assert b["escalated"]


def test_input_limits(client):
    assert client.post("/api/cases", json={"text": "x" * 7000}).status_code == 422
    assert client.post("/api/cases", json={"text": "x" * 30, "as_of": "yesterday"}).status_code == 422
    assert client.get("/api/cases/12345").status_code == 404


def test_eval_endpoint(client):
    r = client.get("/api/eval").json()
    assert r["cases"] == 48 and r["number_drift"]["rate"] == 1.0
