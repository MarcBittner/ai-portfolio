import pytest
from fastapi.testclient import TestClient

from buttonmove.api import app

client = TestClient(app)


def run(choice):
    return client.get(f"/api/play?choice={choice}").json()


def test_the_answer_moves_with_the_one_setting():
    assert run(1)["answer"]["head"] == "No. One alarm would have been lost."
    assert "never rang" in run(1)["story"]["text"]
    assert run(2)["answer"]["head"] == "No. One alarm would have been late."
    assert "Sunday 6:00 PM, 10 hours 20 minutes late" in run(2)["story"]["text"]
    three = run(3)
    assert three["answer"]["head"] == "Yes. Group 3 may move." and "on time" in three["story"]["text"]
    assert three["way_back"]["left_alone"] == 0


def test_a_turn_that_is_opened_is_played_again():
    back = run(2)["way_back"]
    opened = client.get(f"/api/turn?choice=2&k={back['worst']}").json()
    assert opened["left_alone"] == 0 and opened["notes"]


@pytest.mark.parametrize("url", ["/api/play?choice=4", "/api/play", "/api/turn?choice=1&k=120"])
def test_anything_else_is_refused(url):
    assert client.get(url).status_code == 422


def test_health_and_page():
    assert client.get("/health").status_code == 200
    assert "Play the day through both" in client.get("/").text
