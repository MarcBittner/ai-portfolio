import pytest
from fastapi.testclient import TestClient

from golive import ai, api, dicom, hl7, logs

client = TestClient(api.app)


@pytest.fixture(autouse=True)
def fresh():
    client.post("/api/reset")


def failing(site: str) -> set[str]:
    return {c["key"] for c in client.get(f"/api/sites/{site}").json()["checks"] if not c["ok"]}


def test_health_and_page():
    assert client.get("/health").json() == {"status": "ok"}
    assert "go-live desk" in client.get("/").text


def test_seeded_faults_are_found_by_the_checks():
    assert failing("lakeside") == {"ae", "order"}
    assert failing("harbor") == {"uplink"}
    assert failing("summit") == {"processing"}
    assert failing("prairie") == {"tls", "views"}
    assert failing("noord") == {"residency", "syntax"}
    assert failing("bayview") == set()


def test_fixing_every_check_clears_the_site():
    for key in ("ae", "order"):
        res = client.post("/api/sites/lakeside/fix", json={"key": key})
    assert res.json()["verdict"] == "Go"
    assert client.post("/api/sites/lakeside/fix", json={"key": "ae"}).status_code == 409


def test_uplink_need_follows_study_volume():
    check = next(c for c in client.get("/api/sites/harbor").json()["checks"] if c["key"] == "uplink")
    assert check["detail"] == "Needs 35 Mbps at peak, site has 20 Mbps"


def test_reassigning_moves_hours():
    def team():
        return {e["name"]: e for e in client.get("/api/portfolio").json()["team"]}

    assert team()["Dana"]["over"]
    client.post("/api/sites/harbor/assign", json={"engineer": "e3"})
    assert not team()["Dana"]["over"]
    assert team()["Priya"]["load"] == 26


def test_log_diagnosis_cites_lines():
    log = client.get("/api/sites/lakeside").json()["log"]
    found = client.post("/api/diagnose", json={"text": log}).json()["findings"]
    assert [f["key"] for f in found] == ["ae", "order"]
    assert found[0]["evidence"][0]["line"] == 3
    assert logs.diagnose("all quiet") == []


def test_cloud_plan_only_for_on_premise():
    assert client.get("/api/sites/bayview").json()["cloud_plan"] is None
    assert not client.get("/api/sites/summit").json()["cloud_plan"]["ready"]


def test_dicom_and_hl7_round_trip():
    study = dicom.read_study(dicom.make_study("ACC1", "MRN1"))
    assert dicom.check_views(study) == dicom.check_syntax(study) == dicom.check_image_type(study) == ""
    assert hl7.order_keys(hl7.order("ACC1", "MRN1", "20260101")) == ("MRN1", "ACC1")


def test_model_draft_is_checked():
    bad = ai.customer_update("S", "d", ["Item A"], chat=lambda *a: ("The site is ready.", "m"))
    assert bad["source"].startswith("Standard template") and "Item A" in bad["text"]
    good = ai.customer_update("S", "d", ["Item A"], chat=lambda *a: ("Could we look at Item A together?", "m"))
    assert good["source"] == "m"
    echo = ai.customer_update("S", "d", ["Item A"], chat=lambda *a: ("Site: S\nOpen items: Item A", "m"))
    assert "repeated" in echo["checked"]


def test_update_endpoint_falls_back_without_a_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    body = client.post("/api/sites/harbor/update").json()
    assert "Uplink carries peak study volume" in body["text"]
