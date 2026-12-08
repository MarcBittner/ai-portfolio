def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["practices"] == 65


def test_ask_answers_offline(client):
    r = client.post("/api/ask", json={"question": "Which states have the highest claim denial rate?", "use_model": False}).json()
    assert r["status"] == "answered" and len(r["rows"]) == 8 and r["rows"][0]["text"].endswith("%")


def test_ask_refuses_patient_list(client):
    r = client.post("/api/ask", json={"question": "List the names of patients who no-showed last month"}).json()
    assert r["status"] == "refused" and "rows" not in r


def test_no_gateway_is_labelled(client):
    r = client.post("/api/ask", json={"question": "Collections by state"}).json()
    assert r["model"]["tier"] == "offline" and "rule-based" in r["model"]["label"]


def test_eval_and_samples_and_index(client):
    assert client.get("/api/eval").json()["gate_ok"] is True
    assert len(client.get("/api/samples").json()["guided"]) == 6
    assert "Multi-site ops metrics chat" in client.get("/").text


def test_validation_error(client):
    assert client.post("/api/ask", json={"question": "x"}).status_code == 422
