import base64

import pytest
from fastapi.testclient import TestClient

from summarycheck.app import app
from summarycheck.fhir import missing_fields


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def client():
    return TestClient(app)


def post(c, path, **body):
    return c.post(path, json={"report": "r1", "who": "RAD", **body})


def test_refuse_then_sign_then_one_letter_opens_it_again():
    c = client()
    view = post(c, "/api/check").json()
    (remark,) = view["remarks"]
    assert remark["type"] == "side" and view["can_sign"] is False
    refused = post(c, "/api/sign")
    assert refused.status_code == 409 and "open" in refused.json()["detail"]
    view = post(c, "/api/decide", remark=remark["id"], action="refuse").json()
    assert view["can_sign"]
    view = post(c, "/api/sign").json()
    assert view["signed"]
    text = view["summary"][1]["text"]
    view = post(c, "/api/edit", section="summary", index=1, text=text.replace(".", "!")).json()
    assert view["signed"] is None and view["reopened"]
    assert "after signing" in view["log"][-1]["what"]


def test_accepting_the_fix_changes_the_wording_and_clears_the_remark():
    c = client()
    remark = post(c, "/api/check").json()["remarks"][0]
    view = post(c, "/api/decide", remark=remark["id"], action="accept").json()
    assert view["summary"][0]["text"] == "Small right pleural effusion."
    assert view["remarks"] == [] and view["can_sign"]
    entry = view["log"][-1]
    assert (entry["who"], entry["before"], entry["after"]) == ("RAD", "Small left pleural effusion.",
                                                              "Small right pleural effusion.")


def test_every_planted_demo_fault_can_be_accepted_and_signed():
    for report in ("r2", "r3", "r4", "r6", "r7"):
        c = client()
        view = c.post("/api/check", json={"report": report, "who": "RAD"}).json()
        (remark,) = view["remarks"]
        view = c.post("/api/decide", json={"report": report, "who": "RAD", "remark": remark["id"],
                                           "action": "accept"}).json()
        assert view["remarks"] == [], (report, view["remarks"])


def test_visitors_do_not_see_each_other_and_reset_brings_back_the_first_visit():
    a, b = client(), client()
    post(a, "/api/check")
    post(a, "/api/edit", section="summary", index=0, text="Small right pleural effusion.")
    assert post(b, "/api/check").json()["summary"][0]["text"] == "Small left pleural effusion."
    a.post("/api/reset")
    assert post(a, "/api/check").json()["summary"][0]["text"] == "Small left pleural effusion."
    assert post(a, "/api/check").json()["log"] == []


def test_long_text_and_unknown_things_are_refused():
    c = client()
    assert post(c, "/api/edit", section="summary", index=0, text="x" * 301).status_code == 422
    assert post(c, "/api/edit", section="summary", index=99, text="x").status_code == 422
    assert post(c, "/api/decide", remark="nope", action="refuse").status_code == 409
    assert c.post("/api/check", json={"report": "zz"}).status_code == 404


def test_fhir_in_and_out_carry_the_required_fields():
    c = client()
    post(c, "/api/decide", remark=post(c, "/api/check").json()["remarks"][0]["id"], action="accept")
    post(c, "/api/sign")
    out = c.get("/api/fhir", params={"report": "r1"}).json()
    assert out["input"]["resource"]["resourceType"] == "DiagnosticReport"
    assert out["input"]["missing"] == [] and out["output"]["missing"] == []
    assert out["provenance"]["resource"]["entity"][0]["role"] == "revision"
    assert out["provenance"]["missing"] == []
    assert missing_fields({"resourceType": "Provenance", "entity": [{}]}) == [
        "target", "recorded", "agent", "entity.role", "entity.what"]


def test_a_diagnostic_report_can_be_sent_in():
    text = "Findings:\nThere is a fracture of the right wrist.\nImpression:\nFracture of the left wrist."
    body = {"resourceType": "DiagnosticReport", "status": "preliminary", "code": {"text": "Wrist X-ray"},
            "presentedForm": [{"contentType": "text/plain", "data": base64.b64encode(text.encode()).decode()}]}
    assert [r["type"] for r in client().post("/api/fhir/check", json=body).json()["remarks"]] == ["side"]
    del body["code"]
    assert client().post("/api/fhir/check", json=body).status_code == 422


def test_health_and_the_counts_from_this_run():
    assert client().get("/health").status_code == 200
    counts = client().get("/api/trial").json()
    assert counts["recorded"]["faulty"] == 40 and counts["rules"]["clean"] == 40


def test_the_last_summary_sentence_cannot_be_removed():
    c = client()
    post(c, "/api/edit", section="summary", index=1, text="")
    refused = post(c, "/api/edit", section="summary", index=0, text="")
    assert refused.status_code == 422 and "summary" in refused.json()["detail"]
