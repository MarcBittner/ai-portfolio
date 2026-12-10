def test_health_and_page(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "Mission requirements desk" in client.get("/").text


def test_review_then_size_then_approve(client):
    run = client.post("/api/extract", json={"mission": "wildfire"}).json()
    assert run["open"] == 2 and run["design"] is None
    url = f"/api/runs/{run['id']}"
    assert client.post(url + "/approve").status_code == 409
    client.post(url + "/answer", json={"field": "payload_mass_kg", "value": 21.5, "note": "interface sheet is newer"})
    done = client.post(url + "/answer", json={"field": "payload_power_w", "value": 45, "note": "confirmed by vendor"}).json()
    assert done["design"]["chosen"] == "medium"
    assert client.post(url + "/approve").json()["approved"]
    assert client.post(url + "/approve").status_code == 409
    assert "approved" in client.get("/api/audit").json()[-1]["what"]


def test_answer_needs_a_reason_and_cannot_overwrite_confirmed(client):
    url = f"/api/runs/{client.post('/api/extract', json={'mission': 'wildfire'}).json()['id']}/answer"
    assert client.post(url, json={"field": "payload_mass_kg", "value": 20, "note": ""}).status_code == 422
    assert client.post(url, json={"field": "pointing_deg", "value": 1, "note": "because"}).status_code == 409


def test_edited_document_changes_the_result(client):
    docs = [{"id": "spec", "text": "Receiver mass: 7 kg.\nReceiver mass: 9 kg."}]
    run = client.post("/api/extract", json={"mission": "rf-survey", "docs": docs}).json()
    assert run["fields"][0]["status"] == "conflict" and run["open"] == 6


def test_clean_mission_sizes_at_once(client):
    run = client.post("/api/extract", json={"mission": "rf-survey"}).json()
    assert run["open"] == 0 and run["design"]["chosen"] == "small"


def test_bad_proposals_and_eval(client):
    for b in client.get("/api/bad-proposals").json():
        assert client.post(f"/api/bad-proposals/{b['id']}").json()["accepted"] is False
    assert client.get("/api/eval").json()["gate"] is True
