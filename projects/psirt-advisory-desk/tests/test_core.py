from fastapi.testclient import TestClient

from psirt import api, engine, gateway
from psirt.data import REPORTS

client = TestClient(api.app)
T = {t["id"]: t for t in engine.inbox(REPORTS)}


def test_cvss_matches_published_vectors():
    base = {"AV": "N", "AC": "L", "PR": "N", "UI": "N", "S": "U", "C": "H", "I": "H", "A": "H"}
    assert engine.cvss(base) == 9.8
    assert engine.cvss(base | {"S": "C", "PR": "L"}) == 9.9
    assert engine.cvss(base | {"C": "L", "I": "L", "A": "N", "UI": "R", "S": "C", "PR": "N"}) == 6.1
    assert engine.cvss(base | {"C": "N", "I": "N", "A": "N"}) == 0.0


def test_labelled_reports():
    assert engine.evaluate(REPORTS)["misses"] == []


def test_duplicate_and_needs_info():
    assert T["VR-107"]["duplicate_of"] == "VR-101"
    assert T["VR-108"]["status"] == "needs-info" and T["VR-108"]["missing"]


def test_fuzz_harness_only_for_memory_classes():
    assert "LLVMFuzzerTestOneInput" in T["VR-101"]["fuzz"]
    assert T["VR-103"]["fuzz"] is None


def test_publish_gate():
    t = T["VR-101"]
    assert len(engine.publish_gate(t, "", False, False)["blockers"]) == 3
    assert engine.publish_gate(t, "24.2.7", True, True)["ready"]
    assert not engine.publish_gate(T["VR-107"], "24.2.7", True, True)["ready"]


def test_advisory_has_no_exploit_detail():
    body = client.post("/api/advisory/VR-101", json={}).json()
    assert "decode_batch" not in body["advisory"] and "NOT SET" in body["advisory"]


def test_model_draft_accepted_and_rejected(monkeypatch):
    def reply(text):
        monkeypatch.setattr(gateway, "chat", lambda *a, **k: {"text": text, "tier": "free", "label": "", "model": "m", "ms": 1})
        return client.post("/api/advisory/VR-101", json={"use_model": True}).json()

    assert reply("A remote client could corrupt broker memory.")["drafted_by"].startswith("model")
    for bad in ("This has not been exploited.", "Affects 3 versions.", "See CVE-x.", "The decode_batch function fails."):
        assert reply(bad)["drafted_by"] == "template"


def test_gateway_down_falls_back(monkeypatch):
    monkeypatch.setattr(gateway, "URL", "")
    body = client.post("/api/advisory/VR-103", json={"use_model": True}).json()
    assert body["drafted_by"] == "template" and "Model not used" in body["note"]


def test_pasted_report_and_pages():
    r = client.post("/api/triage", json={"title": "Overflow in the broker decoder", "text": "No credentials needed. Broker reads out of bounds. Steps to reproduce: send it."}).json()
    assert r["status"] == "duplicate" and r["severity"] == "Critical"
    assert client.get("/health").json()["reports"] == len(REPORTS)
    assert "researcher" in client.get("/").text
    assert client.get("/api/report/nope").status_code == 404
