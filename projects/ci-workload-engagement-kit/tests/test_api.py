def test_health_and_page(client):
    assert client.get("/health").json()["status"] == "ok"
    html = client.get("/").text
    assert html.count('class="tryit-b"') == 3 and "Technical details" in html


def test_customers(client):
    assert [c["id"] for c in client.get("/api/customers").json()] == ["orchard", "tessera", "quarry"]


def test_plan_flow_with_fix(client):
    p = client.post("/api/plan", json={"customer": "tessera"}).json()
    assert p["status"] == "blocked"
    q = client.post("/api/plan", json={"customer": "tessera", "fixes": [p["diagnosis"][0]["fix_id"]]}).json()
    assert q["status"] == "ready"


def test_bad_input(client):
    assert client.post("/api/plan", json={"customer": "nope"}).status_code == 404
    assert client.post("/api/plan", json={"customer": "tessera", "fixes": ["bogus:x"]}).status_code == 422
    assert client.post("/api/plan", json={"customer": "tessera", "fixes": ["tool:nope:x"]}).status_code == 422
    assert client.post("/api/explain", json={"customer": "tessera", "audience": "x"}).status_code == 422
    assert client.post("/api/ask", json={"customer": "tessera", "text": "x"}).status_code == 422


def test_ask(client):
    r = client.post("/api/ask", json={"customer": "orchard", "text": "Run a two-day workshop"}).json()
    assert r["route"] == "route_out"


def test_explain_without_gateway_is_labelled_template(client):
    r = client.post("/api/explain", json={"customer": "quarry", "audience": "executive"}).json()
    assert r["tier"] == "offline" and "no engagement" in r["text"]
    r = client.post("/api/explain", json={"customer": "orchard", "audience": "executive"}).json()
    assert "hours" in r["text"] and "$" in r["text"]


def test_eval_endpoint(client):
    assert client.get("/api/eval").json()["gate_pass"] is True
