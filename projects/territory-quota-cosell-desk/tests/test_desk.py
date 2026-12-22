import pytest
from fastapi.testclient import TestClient

from territorydesk.api import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh():
    client.post("/api/reset")


def account(view, key):
    return next(a for a in view["accounts"] if a["id"] == key)


def test_plan_respects_meeting_slots_time_and_late_delivery():
    v = client.get("/api/territory").json()
    assert v["meetings_used"] <= v["meeting_slots"]
    assert not account(v, "alishan")["in_plan"]
    assert "weeks" in account(v, "sunmoon")["blocked"]
    weighted = sum(a["value"] * a["probability"] for a in v["accounts"] if a["in_plan"])
    assert v["forecast"] == v["closed"] + round(weighted)
    assert v["gap"] == v["target"] - v["forecast"]


def test_recovery_plan_unblocks_the_expansion():
    v = client.post("/api/accounts/alishan/recover").json()
    assert account(v, "alishan")["in_plan"]


def test_slip_replans_and_lowers_forecast():
    before = client.get("/api/territory").json()
    after = client.post("/api/accounts/banyan/slip").json()
    assert not account(after, "banyan")["in_plan"]
    assert after["forecast"] < before["forecast"]


def test_partner_without_industry_experience_is_refused():
    r = client.post("/api/accounts/banyan/partner", json={"partner": "lotus"})
    assert r.status_code == 409
    assert "insurance" in r.json()["detail"]


def test_brief_figures_match_the_business_case_in_both_languages():
    a = account(client.get("/api/territory").json(), "jadeport")
    assert a["case"]["hours_per_year"] == 3100 * 14 * 12 // 60
    for lang in ("en", "zh"):
        assert f"{a['case']['saving_per_year']:,}" in " ".join(a["brief"][lang])
