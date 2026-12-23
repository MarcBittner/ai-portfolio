from fastapi.testclient import TestClient

from pursuitdesk import ai, data, rules
from pursuitdesk.api import app

client = TestClient(app)


def account(account_id):
    return next(a for a in data.accounts() if a["id"] == account_id)


def test_sizing_counts_modules_and_months():
    s = rules.sizing(account("cierzo")["site"], 3)
    assert (s["fits"], s["gpus"], s["factory_months"], s["campus_months"]) == (5, 15999, 7, 30)
    assert rules.sizing(account("basin")["site"], 2)["factory_months"] == 15


def test_forecast_follows_evidence_not_the_call():
    assert rules.supported(account("redmesa")) == "Commit"
    assert rules.supported(account("harbor")) == "Pipeline"
    assert rules.view(account("harbor"))["overcalled"]


def test_late_power_cannot_be_committed():
    a = account("redmesa")
    a["site"]["ready_months"] = 14
    assert rules.supported(a) == "Best case"


def test_evidence_moves_the_forecast_and_reset_restores_it():
    before = client.post("/api/reset").json()["forecast"]["supported_commit_musd"]
    for element in ("decision_process", "paper_process"):
        r = client.post("/api/accounts/cierzo/evidence", json={"element": element, "note": "Board date set in writing"})
    assert r.json()["forecast"]["supported_commit_musd"] > before
    assert client.post("/api/reset").json()["forecast"]["supported_commit_musd"] == before


def test_bad_input_is_refused():
    assert client.post("/api/accounts/cierzo/evidence", json={"element": "pain", "note": "yes"}).status_code == 422
    assert client.post("/api/accounts/nobody/brief", json={"persona": "finance"}).status_code == 404
    assert client.post("/api/accounts/cierzo/terms", json={"modules": 0, "discount": 0}).status_code == 422


def test_pricing_authority_and_site_limit():
    a = account("harbor")
    assert rules.deal(a)["approver"] == "Chief executive and finance"
    a["modules"] = 3
    assert "holds 2 modules" in rules.deal(a)["blocker"]


def test_no_brief_for_a_deal_the_site_cannot_hold():
    client.post("/api/reset")
    client.post("/api/accounts/harbor/terms", json={"modules": 3, "discount": 0})
    r = client.post("/api/accounts/harbor/brief", json={"persona": "power"})
    assert r.status_code == 409 and "Fix the deal first" in r.json()["detail"]
    client.post("/api/reset")


def test_brief_rejects_invented_figures():
    v = rules.view(account("cierzo"))
    bad = ai.brief(v, "finance", chat=lambda *_: ("You will save $999M.", "m"))
    assert bad["source"].startswith("Standard") and "999" in bad["checked"]
    for claim in ("We have installed 3 modules.", "Live 30 months earlier."):
        assert ai.brief(v, "finance", chat=lambda *_, t=claim: (t, "m"))["source"].startswith("Standard")
    good = ai.brief(v, "operations", chat=lambda *_: ("First compute in 7 months, not 30.", "m"))
    assert good["source"] == "m"


def test_pages_serve():
    assert client.get("/health").json() == {"status": "ok"}
    assert "Pursuit Desk" in client.get("/").text
    assert client.get("/static/app.js").status_code == 200
