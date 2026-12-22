import pytest
from fastapi.testclient import TestClient

from margindesk import models
from margindesk.app import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh():
    client.post("/api/reset")


def test_flags_quotes_above_the_usual_discount():
    d = client.get("/api/pricing").json()
    assert 0 < d["flagged"] < d["quotes"] * 0.15
    assert all(line["discount"] - line["expected"] > models.FLAG_POINTS for line in d["lines"])


def test_override_needs_a_reason_and_removes_the_leak():
    before = client.get("/api/pricing").json()
    line = before["lines"][0]
    url = f"/api/quotes/{line['id']}/review"
    assert client.post(url, json={"decision": "override", "reason": " "}).status_code == 422
    after = client.post(url, json={"decision": "override", "reason": "Competitive bid"}).json()
    assert after["leak"] == pytest.approx(before["leak"] - line["leak"])


def test_forecast_beats_last_year_on_every_family():
    for family in ("Terminals", "Connectors", "Sensors", "Relays"):
        d = client.get(f"/api/forecast/{family}").json()
        assert len(d["forecast"]) == 12
        assert d["error_model"] < d["error_last_year"]


def test_scenario_and_limits():
    flat = client.get("/api/forecast/Sensors").json()["scenario"]
    assert flat["revenue"] == pytest.approx(flat["base_revenue"])
    assert client.get("/api/forecast/Sensors?price_change=0.5").status_code == 422
    assert client.get("/api/forecast/Widgets").status_code == 404


def test_only_live_initiatives_can_be_confirmed():
    assert client.post("/api/portfolio/pipeline/confirm", json={"amount": 1}).status_code == 409
    before = client.get("/api/portfolio").json()
    after = client.post("/api/portfolio/demand/confirm", json={"amount": 280000}).json()
    assert after["confirmed"] == before["confirmed"] + 280000


def test_legacy_report_cannot_retire_until_it_matches():
    assert not client.get("/api/migration").json()["matches"]
    assert client.post("/api/migration/retire").status_code == 409
    assert client.post("/api/migration/include-credits").json()["matches"]
    assert client.post("/api/migration/retire").json()["retired"]
