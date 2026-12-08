from fastapi.testclient import TestClient

from azure_walkthrough import explain, llm
from azure_walkthrough.api import app
from azure_walkthrough.samples import sample_text

c = TestClient(app)
S = sample_text("starter")


def post(path, **kw):
    return c.post(path, json={"bicep": S, **kw})


def test_health_and_page():
    assert c.get("/health").json()["ok"] is True
    assert "azure-bicep-walkthrough-kit" in c.get("/").text


def test_samples_and_analyze():
    assert len(c.get("/api/samples").json()["samples"]) == 3
    d = post("/api/analyze").json()
    assert d["summary"]["findings"] == len(d["findings"]) > 8 and len(d["walkthrough"]) == d["summary"]["resources"]
    assert any(a["role"] == "Contributor" and a["ptype"] == "User" for a in d["iam"])


def test_bad_bicep_is_a_400_with_message():
    r = c.post("/api/analyze", json={"bicep": "resource a 'T@1' = ["})
    assert r.status_code == 400 and "Bicep error" in r.json()["detail"]
    assert c.post("/api/analyze", json={"bicep": "param x string = 'a'"}).status_code == 400


def test_troubleshoot_metrics_records_grade():
    b = sample_text("broken-access")
    assert c.post("/api/troubleshoot", json={"bicep": b, "scenario": "ssh"}).json()["evaluation"]["verdict"] == "blocked"
    assert c.post("/api/troubleshoot", json={"bicep": b, "scenario": "nope"}).status_code == 404
    assert len(c.post("/api/metrics", json={"bicep": b, "metric_set": "steady"}).json()["readings"]) == 4
    assert post("/api/records").text.count("\n") > 10
    g = post("/api/grade", record="walk:st", answer="LRS").json()
    assert g["score"] < 1 and g["missing"]
    assert post("/api/grade", record="walk:zzz", answer="x").status_code == 404


def test_explain_offline_labels_source(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    fid = post("/api/analyze").json()["findings"][0]["id"]
    d = post("/api/explain", item=fid, audience="auditor", use_llm=True).json()
    assert d["source"].startswith("offline rules") and d["audience"] == "auditor"
    assert post("/api/explain", item="nope").status_code == 404


def test_model_reply_with_invented_number_is_rejected(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("It opens port 9999 to everyone.", "fallback", "small model"))
    fid = next(f["id"] for f in post("/api/analyze").json()["findings"] if f["rule"] == "nsg_open_mgmt")
    d = post("/api/explain", item=fid, use_llm=True).json()
    assert "9999" not in d["text"] and "rejected by validator" in d["source"]


def test_model_reply_with_known_numbers_is_kept(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("Port 22 is open to everyone at priority 100.", "fallback", "small CPU model"))
    fid = next(f["id"] for f in post("/api/analyze").json()["findings"] if f["rule"] == "nsg_open_mgmt")
    d = post("/api/explain", item=fid, use_llm=True).json()
    assert d["source"] == "small CPU model" and "priority 100" in d["text"]


def test_numbers_validator():
    assert explain.valid("Port 22 and 3389", "ports 22, 3389") and not explain.valid("Port 8080", "ports 22")
