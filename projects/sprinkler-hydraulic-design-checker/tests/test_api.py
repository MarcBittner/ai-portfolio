from fastapi.testclient import TestClient

from shdc.api import app
from shdc.golden import SAMPLES

c = TestClient(app)


def test_health_info_page():
    assert c.get("/health").json() == {"status": "ok"}
    assert len(c.get("/api/info").json()["samples"]) == 3
    assert "Sprinkler" in c.get("/").text


def test_parse_calc_review_flow():
    d = c.post("/api/parse", json={"text": SAMPLES[1]["text"]}).json()
    assert d["source"] == "rule parser" and len(d["network"]["pipes"]) > 20
    r = c.post("/api/calc", json={"network": d["network"], "design": d["design"]}).json()
    assert not r["ok"] and {x["id"] for x in r["checks"] if x["status"] == "fail"} == {"supply", "velocity"}
    f = c.post("/api/review", json={"network": d["network"], "design": d["design"]}).json()
    assert f["solved"] and f["review"]["source"].startswith("template")


def test_edit_pipe_size_changes_result():
    d = c.post("/api/parse", json={"text": SAMPLES[0]["text"]}).json()
    a = c.post("/api/calc", json={"network": d["network"], "design": d["design"]}).json()
    for p in d["network"]["pipes"]:
        p["size"] = "1.5" if p["id"].startswith("B") else "2"
    b = c.post("/api/calc", json={"network": d["network"], "design": d["design"]}).json()
    assert a["required_psi"] > b["required_psi"] and b["ok"]


def test_dxf_endpoints_and_validation():
    d = c.post("/api/parse", json={"text": SAMPLES[0]["text"]}).json()
    text = c.post("/api/dxf/export", json=d["network"]).text
    n = c.post("/api/dxf/import", json={"text": text}).json()
    assert len(n["pipes"]) == len(d["network"]["pipes"])
    assert c.post("/api/dxf/import", json={"text": "0\nSECTION\n2\nENTITIES\n0\nENDSEC\n0\nEOF\n"}).status_code == 422
    assert c.post("/api/parse", json={"text": "short"}).status_code == 422
    assert c.post("/api/parse", json={"text": "Light hazard, 2 branch lines, 70 psi static, 80 psi residual at 500 gpm"}).status_code == 422
    assert c.post("/api/calc", json={"network": {"source": "X", "nodes": [], "pipes": []}, "design": {}}).status_code == 422


def test_eval_endpoint():
    assert c.get("/api/eval").json()["gate_failures"] == []
