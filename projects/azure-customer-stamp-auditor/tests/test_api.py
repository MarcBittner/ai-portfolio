from fastapi.testclient import TestClient

from stamp_auditor.api import app

c = TestClient(app)


def test_health_and_flow():
    assert c.get("/health").json()["ok"]
    fl = c.get("/api/sample").json()["fleet"]
    a = c.post("/api/audit", json={"fleet": fl}).json()
    assert a["summary"]["stamps"] == 5 and a["summary"]["clean"] == ["Elm Health"]
    o = c.post("/api/onboard", json={"fleet": fl, "customer": "Fir Clinics", "region": "centralus"}).json()
    assert o["isolated"] and len(o["fleet"]["stamps"]) == 6
    d = c.post("/api/drill", json={"fleet": fl, "customer": "Dune Hospitals"}).json()
    assert d["verdict"] == "fail" and d["rto_min"] == 190


def test_errors():
    fl = c.get("/api/sample").json()["fleet"]
    assert c.post("/api/audit", json={"fleet": {"stamps": []}}).status_code == 400
    assert c.post("/api/drill", json={"fleet": fl, "customer": "Nobody"}).status_code == 404
    assert c.post("/api/onboard", json={"fleet": fl, "customer": "Alder Health", "region": "eastus2"}).status_code == 400


def test_explain_offline():
    fl = c.get("/api/sample").json()["fleet"]
    r = c.post("/api/explain", json={"fleet": fl, "item": "N1:Cedar Care"}).json()
    assert "offline" in r["source"] and "Cedar Care" in r["text"]
    r = c.post("/api/explain", json={"fleet": fl, "item": "drill:Dune Hospitals"}).json()
    assert "190" in r["text"]
