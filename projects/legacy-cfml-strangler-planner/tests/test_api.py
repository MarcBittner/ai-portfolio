def test_health_and_page(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "Legacy CFML strangler planner" in client.get("/").text


def test_modules_scan_port(client):
    assert len(client.get("/api/modules").json()) == 5
    r = client.post("/api/scan", json={"module": "take_payment.cfm"}).json()
    assert r["classes"] == ["PCI"]
    b = client.post("/api/port", json={"module": "take_payment.cfm"}).json()
    assert b["pci_scope_reduced"]
    assert client.post("/api/port", json={"module": "enroll_member.cfm"}).status_code == 409
    assert client.post("/api/scan", json={"module": "nope"}).status_code == 404


def test_pasted_source(client):
    src = '<cfquery name="q">SELECT agent_name FROM agents WHERE agent_id = #url.id#</cfquery>'
    r = client.post("/api/scan", json={"module": "", "source": src}).json()
    assert r["findings"][0]["kind"] == "sql-injection"
    assert client.post("/api/port", json={"module": "", "source": src}).json()["params"] == ["id"]


def test_model_falls_back_without_gateway(client):
    j = client.post("/api/port/model", json={"module": "quote_lookup.cfm"}).json()
    assert j["source"] == "deterministic" and "pool.query" in j["code"]


def test_plan_and_note(client):
    p = client.post("/api/plan", json={"multiple": 8}).json()
    assert p["before"]["status"] == "page"
    n = client.post("/api/plan/note", json={}).json()
    assert n["source"] == "deterministic" and "[W1]" in n["text"]
    assert client.post("/api/plan", json={"multiple": 99}).status_code == 422


def test_eval_endpoint(client):
    j = client.get("/api/eval").json()
    assert j["passed"] and "finding:sql-injection" in j["table"]
