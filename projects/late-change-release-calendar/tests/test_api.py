import pytest
from fastapi.testclient import TestClient

from relcal.api import app

client = TestClient(app)


def test_health_and_page():
    assert client.get("/health").status_code == 200
    assert "Plan the calendar again" in client.get("/").text


def test_plan_and_excel_and_input_files():
    assert client.get("/api/plan?late=4").json()["headline"].startswith("Four releases move")
    assert client.get("/api/plan.xlsx?late=2").content[:2] == b"PK"
    assert "backout_plan" in client.get("/files/change_request.csv").text
    assert client.get("/files/settings.json").status_code == 404


@pytest.mark.parametrize("value", ["5", "-1", "two", "1.5"])
def test_only_the_five_positions_of_the_menu_are_accepted(value):
    assert client.get(f"/api/plan?late={value}").status_code == 422
    assert client.get(f"/api/calendar?late={value}").status_code == 422


def test_one_visitor_does_not_change_what_the_next_one_sees():
    before = client.get("/api/calendar").json()
    client.get("/api/plan?late=4")
    assert client.get("/api/calendar").json() == before
