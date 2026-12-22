import pytest
from fastapi.testclient import TestClient

from supportdesk import ai, clients
from supportdesk.api import app
from supportdesk.diagnose import diagnose
from supportdesk.etl import pipeline

FIELDS = {"harbor": "store_columns", "pinecrest": "load_type", "lakeside": "watermark_column", "copperline": "steps"}


@pytest.mark.parametrize("cid,field", FIELDS.items())
def test_each_client_fails_diagnoses_and_recovers(cid, field):
    c = clients.build()[cid]
    assert not all(x["ok"] for x in pipeline(c, c["control"])["checks"])
    found = diagnose(c, c["control"])
    assert found["field"] == field
    fixed = dict(c["control"], **{field: found["value"]})
    assert all(x["ok"] for x in pipeline(c, fixed)["checks"])
    assert diagnose(c, fixed) is None


def test_ticket_flow_enforces_order(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    api = TestClient(app)
    api.post("/api/reset")
    base = "/api/tickets/INC-4101"
    assert api.post(base + "/apply").status_code == 409
    assert api.post(base + "/test-fix").status_code == 409
    assert api.post(base + "/close").status_code == 409
    assert api.post(base + "/diagnose").status_code == 200
    assert api.post(base + "/test-fix").json()["passed"] is True
    api.post(base + "/update")
    assert api.post(base + "/apply").status_code == 200
    assert api.post(base + "/close").status_code == 409
    api.post(base + "/update")
    closed = api.post(base + "/close").json()
    assert closed["closed"] and closed["runbook"][0]["ticket"] == "INC-4101"
    assert "Harbor Point" in [r["store"] for r in closed["by_store"]]
    assert api.get("/api/tickets").json()[-1]["id"] == "INC-4101"
    assert api.get("/api/tickets/INC-0").status_code == 404


def test_model_draft_is_checked():
    t = clients.TICKETS[0]
    good = "INC-4101: the store sales dashboard is fixed, so you can use it at the regional meeting today."
    assert ai.problems(good, t, True) == []
    assert "quotes a figure" in ai.problems(good + " Harbor Point now stands at 4,746.00.", t, True)
    assert "claims a fix that has not happened" in ai.problems("INC-4101: it is fixed, carry on with your day.", t, False)
    assert "technical jargon" in ai.problems("INC-4101: the watermark was wrong on the nightly load run.", t, False)


def test_report_keeps_old_stores_while_new_one_is_missing():
    c = clients.build()["copperline"]
    assert [r["store"] for r in pipeline(c, c["control"])["by_store"]] == ["Airport", "Mill Street"]
