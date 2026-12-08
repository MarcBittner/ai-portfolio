def test_health_and_page(client):
    assert client.get("/health").json()["status"] == "ok"
    html = client.get("/").text
    assert html.count('class="tryit-b"') == 3 and "Technical details" in html


def test_customers_and_inventory(client):
    names = [c["id"] for c in client.get("/api/customers").json()]
    assert names == ["brightloom", "kestrel", "aldermoor"]
    inv = client.post("/api/inventory", json={"customer": "kestrel"}).json()
    assert inv["probes"]["ehr"]["dns"] == "nxdomain" and inv["groups"]["clinicians"] == 18


def test_plan_flow_with_fix(client):
    p = client.post("/api/plan", json={"customer": "kestrel"}).json()
    assert p["status"] == "blocked"
    q = client.post("/api/plan", json={"customer": "kestrel", "fixes": [p["findings"][0]["fix_id"]]}).json()
    assert q["status"] == "ready"


def test_bad_input(client):
    assert client.post("/api/plan", json={"customer": "nope"}).status_code == 404
    assert client.post("/api/plan", json={"customer": "kestrel", "fixes": ["bogus:x"]}).status_code == 422
    assert client.post("/api/explain", json={"customer": "kestrel", "audience": "x"}).status_code == 422


def test_explain_without_gateway_is_labelled_template(client):
    r = client.post("/api/explain", json={"customer": "aldermoor", "audience": "executive"}).json()
    assert r["tier"] == "offline" and "disqualify early" in r["text"]


def test_eval_endpoint(client):
    assert client.get("/api/eval").json()["gate_pass"] is True
