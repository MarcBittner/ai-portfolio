from fastapi.testclient import TestClient

from bsad import api, design


def client(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    return TestClient(api.app)


def test_health_and_index(monkeypatch):
    c = client(monkeypatch)
    assert c.get("/health").json()["status"] == "ok"
    page = c.get("/").text
    assert "Backend security architecture desk" in page and "Synthetic" in page
    assert "threat-model" in page and "review a new backend design" in page


def test_architecture_and_portfolio(monkeypatch):
    c = client(monkeypatch)
    arch = c.get("/api/architecture").json()
    assert arch["counts"]["services"] == 6 and arch["counts"]["zones"] == 5
    assert any(f["to"] == "Signing service" for f in arch["flows"])
    p = c.get("/api/portfolio").json()["apps"]
    assert len(p) == 6 and p[0]["id"] == "withdrawal-api"


def test_register_csv_and_404(monkeypatch):
    c = client(monkeypatch)
    r = c.get("/api/register/withdrawal-api").json()
    assert r["app"]["id"] == "withdrawal-api" and r["rows"]
    assert any(row["id"] == "withdrawal-api:TH-03" and not row["covered"] for row in r["rows"])
    assert c.get("/api/register/nope").status_code == 404
    assert c.get("/api/register-csv/withdrawal-api").text.startswith("id,threat")
    assert c.get("/api/register-csv/nope").status_code == 404


def test_pattern_document(monkeypatch):
    c = client(monkeypatch)
    doc = c.get("/api/pattern/signing-service").text
    assert doc.startswith("# Secure design pattern: Signing service")
    assert "Key zone" in doc and "NIST 800-53" in doc
    assert c.get("/api/pattern/nope").status_code == 404


def test_design_samples_review_and_brief(monkeypatch):
    c = client(monkeypatch)
    s = c.get("/api/design/samples").json()["samples"]
    assert set(s) == {"withdrawal_v2", "indexer_v2", "webhook_hardened"}
    r = c.post("/api/design", json={"facts": s["withdrawal_v2"]["facts"]}).json()
    assert r["verdict"] == "HOLD" and r["findings"]
    b = c.post("/api/design/brief", json={"facts": s["indexer_v2"]["facts"], "label": "Deposit indexer v2"},
               headers={"x-visitor-id": "t1"}).json()
    assert "source" in b and "conditions" in b["text"].lower()
    assert c.post("/api/design", json={"facts": {}}).json()["verdict"] == "HOLD"


def test_register_brief(monkeypatch):
    c = client(monkeypatch)
    b = c.post("/api/register/chain-indexer/brief", json={"model": False}).json()
    assert "Chain indexer" in b["text"] and "no model configured" in b["source"]
    assert c.post("/api/register/nope/brief", json={"model": False}).status_code == 404


def test_status_validates_decisions(monkeypatch):
    c = client(monkeypatch)
    s = c.post("/api/status", json={"decisions": {"withdrawal-api:TH-03": {"action": "mitigate", "note": ""}}}).json()
    assert "withdrawal-api:TH-03" in s["errors"]
    ok = c.post("/api/status", json={"decisions": {
        "withdrawal-api:TH-03": {"action": "mitigate", "note": "policy tests in release 9"}}}).json()
    assert ok["closed"] == 1 and not ok["errors"]
    assert design.SAMPLES
