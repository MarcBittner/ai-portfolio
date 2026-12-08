def test_health_and_index(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "Prototype A/B significance lab" in client.get("/").text


def test_ideas_and_experiment(client):
    ideas = client.get("/api/ideas").json()
    assert {i["id"] for i in ideas["ideas"]} == {"support", "leads", "invoices"}
    r = client.get("/api/experiment", params={"idea": "support", "n": 200}).json()
    assert r["result"]["verdict"] == "B is better"
    assert len(r["disagreements"]) <= 6


def test_bad_inputs(client):
    assert client.get("/api/experiment", params={"idea": "nope"}).status_code == 404
    assert client.get("/api/experiment", params={"idea": "support", "n": 5}).status_code == 422
    assert client.get("/api/experiment", params={"idea": "support", "n": 9999}).status_code == 422


def test_llm_without_gateway_and_visitor_limit(client):
    assert client.post("/api/llm", params={"idea": "support"}).json()["available"] is False
    for _ in range(10):
        last = client.post("/api/llm", params={"idea": "support"})
    assert last.status_code == 429


def test_eval_endpoint(client):
    assert client.get("/api/eval").json()["passed"] is True
