from pocdesk.samples import SAMPLES


def test_health(client):
    assert client.get("/health").json() == {"status": "ok", "samples": 3}


def test_scope_end_to_end(client):
    r = client.post("/api/scope", json={"text": SAMPLES[0]["text"]}).json()
    assert r["study"]["ranking"][0] == "A" and r["charter"]["chosen"] == "A"
    assert r["charter"]["success_criteria"] and "Option A" in r["summary_template"]


def test_pick_changes_charter(client):
    r = client.post("/api/scope", json={"text": SAMPLES[0]["text"], "pick": "D"}).json()
    assert r["charter"]["chosen"] == "D"


def test_bad_input(client):
    assert client.post("/api/scope", json={"text": "too short"}).status_code == 422
    assert client.post("/api/scope", json={"text": "Nothing of interest is written in this paragraph at all."}).status_code == 422


def test_assist_labels_offline(client):
    r = client.post("/api/assist", json={"text": SAMPLES[0]["text"]}).json()
    assert r["model"]["ran"] is False and r["summary"]["tier"] == "offline" and "Option A leads" in r["summary"]["text"]


def test_eval_and_ui(client):
    assert client.get("/api/eval").json()["gate_pass"] is True
    assert "scoping desk" in client.get("/").text
