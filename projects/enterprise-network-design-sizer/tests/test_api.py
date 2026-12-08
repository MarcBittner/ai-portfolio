def test_health(client):
    assert client.get("/health").json()["status"] == "ok"


def test_page_serves(client):
    r = client.get("/")
    assert r.status_code == 200 and "Enterprise network design sizer" in r.text


def test_customers_and_notes_are_numbered(client):
    assert client.get("/api/customers").json()["guided"][0] == "cedar-point"
    c = client.get("/api/customer/cedar-point").json()
    assert c["notes"][0][0] == 1 and c["sites"]


def test_analyze_then_design_clean(client):
    a = client.get("/api/customer/cedar-point/analyze").json()
    assert a["code_pain"] == "security_compliance" and a["requirements"]
    d = client.post("/api/customer/cedar-point/design").json()
    assert d["status"] == "ready" and d["bom"]["hardware"] > 0


def test_broken_customer_fix_loop_over_http(client):
    d = client.post("/api/customer/bluff-street/design").json()
    assert d["status"] == "blocked"
    fixed = client.post("/api/customer/bluff-street/design", json={"renumber": d["fixes"][0]["apply"]["renumber"]}).json()
    assert fixed["status"] == "ready"


def test_brief_without_gateway_is_template_and_says_so(client):
    r = client.post("/api/customer/mesa-verde/brief").json()
    assert r["tier"] == "offline" and "Design ready" in r["text"] and r["grounded"]


def test_bad_inputs_are_rejected(client):
    assert client.get("/api/customer/nope/analyze").status_code == 404
    assert client.post("/api/customer/bluff-street/design", json={"renumber": {"x/y": "10.0.0.0/24"}}).status_code == 422
    assert client.post("/api/customer/bluff-street/design", json={"renumber": {"river/staff": "not-a-net"}}).status_code == 422


def test_eval_endpoint(client):
    assert client.get("/api/eval").json()["gate"] == "PASS"


def test_opinion_offline(client):
    assert client.get("/api/customer/mesa-verde/opinion").json()["status"] == "offline"
