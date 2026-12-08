def test_health_and_page(client):
    assert client.get("/health").json()["status"] == "ok"
    html = client.get("/").text
    assert html.count('class="tryit-b"') == 3 and "Technical details" in html


def test_customers_and_engagement(client):
    assert [c["id"] for c in client.get("/api/customers").json()] == ["harborline", "fenwick", "orrin"]
    e = client.post("/api/engagement", json={"customer": "fenwick"}).json()
    assert e["release"]["status"] == "failed" and "ImagePullBackOff" in "\n".join(e["logs"]) and e["analysis"]["plan"]


def test_diagnose_generate_validate_flow(client):
    d = client.post("/api/diagnose", json={"customer": "fenwick"}).json()
    assert {f["id"] for f in d["findings"]} == {"image_pull_unauthorized", "storage_class_missing", "probe_port_mismatch"}
    g = client.post("/api/generate", json={"customer": "fenwick"}).json()
    assert g["status"] == "ready"
    again = client.post("/api/validate", json={"customer": "fenwick", "values": g["values"]}).json()
    assert again["status"] == "ready"
    theirs = client.post("/api/suggestion", json={"customer": "fenwick"}).json()["values"]
    assert client.post("/api/validate", json={"customer": "fenwick", "values": theirs}).json()["status"] == "blocked"


def test_bad_input(client):
    assert client.post("/api/generate", json={"customer": "nope"}).status_code == 404
    assert client.post("/api/explain", json={"customer": "fenwick", "audience": "x"}).status_code == 422
    assert client.post("/api/validate", json={"customer": "fenwick", "values": "x" * 7000}).status_code == 422


def test_explain_without_gateway_is_labelled_template(client):
    r = client.post("/api/explain", json={"customer": "orrin", "audience": "product"}).json()
    assert r["tier"] == "offline" and "1.22" in r["text"]
    r = client.post("/api/explain", json={"customer": "fenwick", "audience": "customer"}).json()
    assert "3 fault" in r["text"]


def test_eval_endpoint(client):
    assert client.get("/api/eval").json()["gate_pass"] is True
