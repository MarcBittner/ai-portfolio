from fastapi.testclient import TestClient

from payerlive import claims_system as cs
from payerlive import main, reader
from payerlive.documents import INBOX


def client():
    return TestClient(main.app)


def test_first_view_is_not_ready():
    s = client().get("/api/state").json()
    assert not s["ready"]
    assert [g["ok"] for g in s["gate"]] == [False, False, False]


def test_v2_reads_the_inbox_and_v3_is_blocked():
    c = client()
    assert c.get("/api/tests/v2").json()["blocked"] == []
    assert any("Procedure" in r for r in c.get("/api/tests/v3").json()["blocked"])
    assert c.post("/api/release/v3").status_code == 409
    assert c.post("/api/release/v2").json()["version"] == "v2"


def test_send_fails_until_the_mapping_is_fixed_and_is_idempotent():
    c = client()
    s = c.post("/api/docs/PA-7001/send").json()
    assert s["deliveries"][0]["code"] == 422
    s = c.put("/api/mapping", json={"member_id_format": "digits_only", "date_format": "us",
                                    "icd10_format": "no_dot"}).json()
    s = c.post("/api/docs/PA-7001/send").json()
    assert s["deliveries"][0]["code"] == 201
    assert c.post("/api/docs/PA-7001/send").json()["deliveries"][0]["code"] == 409
    assert c.post("/api/simulate-webhook", json={"forged": True}).json()["deliveries"][0]["code"] == 401
    s = c.post("/api/simulate-webhook", json={"forged": False}).json()
    assert s["docs"][0]["status"] == "approved by claims system"


def test_coverage_rule_holds_a_request_and_override_needs_a_reason():
    c = client()
    assert c.post("/api/docs/PA-7003/send").status_code == 409
    no_reason = {"field": "service_date", "value": "2027-05-02"}
    assert c.post("/api/docs/PA-7003/override", json=no_reason).status_code == 422
    s = c.post("/api/docs/PA-7003/override",
               json={"field": "service_date", "value": "05/02/2027", "reason": "year misread"}).json()
    assert [d for d in s["docs"] if d["id"] == "PA-7003"][0]["problems"] == []


def test_model_values_must_be_in_the_document():
    text = INBOX[0]["text"]
    fields = reader.ground({"cpt": "99999", "member_id": "LMH-440128", "npi": "149775854"}, text)
    assert fields["cpt"]["rejected"] == "99999" and fields["cpt"]["value"] == ""
    assert fields["npi"]["value"] == ""
    assert fields["member_id"]["value"] == "LMH-440128"


def test_no_model_configured_is_a_424(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert client().post("/api/docs/PA-7001/read", json={"with": "model"}).status_code == 424


def test_webhook_endpoint_checks_the_signature():
    c = client()
    body, signature = cs.status_webhook("LM-AUTH-1", cs.WEBHOOK_SECRET)
    assert c.post("/api/webhooks/claims-status", content=body, headers={"x-signature": signature}).status_code == 200
    assert c.post("/api/webhooks/claims-status", content=body, headers={"x-signature": "no"}).status_code == 401


def test_guide_downloads_privately():
    r = client().get("/api/guide")
    assert "attachment" in r.headers["content-disposition"]
    assert r.headers["cache-control"] == "private, no-store"
