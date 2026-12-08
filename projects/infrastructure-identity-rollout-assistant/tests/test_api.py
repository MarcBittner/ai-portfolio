import yaml

from idrollout.data import CUSTOMERS


def test_health_and_index(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "Infrastructure identity rollout assistant" in client.get("/").text


def test_review_each_customer(client):
    for cid in CUSTOMERS:
        r = client.post("/api/review", json={"customer": cid})
        assert r.status_code == 200
        body = r.json()
        assert body["generated"]["ready"] and body["plan"]["phases"]
    assert client.post("/api/review", json={"customer": "nope"}).status_code == 404


def test_broken_customer_review_shows_cause_and_verified_fix(client):
    d = client.post("/api/review", json={"customer": "meridian-retail"}).json()["deployed"]
    assert d["diagnoses"][0]["code"] == "SSO_CLAIM_MISMATCH" and d["after_fix"]["passed"]


def test_pasted_inventory_and_errors(client):
    text = CUSTOMERS["kestrel-logistics"].text
    assert client.post("/api/review", json={"inventory": text}).json()["deployed"]["diagnoses"]
    bad = client.post("/api/review", json={"inventory": "customer: x"})
    assert bad.status_code == 422 and "missing section" in bad.json()["error"]
    too_big = client.post("/api/review", json={"inventory": "x" * 250_000})
    assert too_big.status_code in (413, 422)


def test_explain_offline_template_is_labelled(client):
    r = client.post("/api/explain", json={"customer": "meridian-retail", "kind": "diagnosis", "code": "SSO_CLAIM_MISMATCH"}).json()
    assert r["tier"] == "offline" and "3 of 6" in r["text"] and r["grounded"]
    p = client.post("/api/explain", json={"customer": "harbor-payments", "kind": "plan"}).json()
    assert "4 resources" in p["text"]
    assert client.post("/api/explain", json={"customer": "atlas-health", "kind": "diagnosis", "code": "X"}).status_code == 404


def test_inventory_endpoint_returns_valid_yaml(client):
    d = yaml.safe_load(client.get("/api/inventory/harbor-payments").json()["inventory"])
    assert d["customer"].startswith("Harbor")
    assert client.get("/api/inventory/nope").status_code == 404


def test_eval_endpoint(client):
    assert client.get("/api/eval").json()["passed"]
