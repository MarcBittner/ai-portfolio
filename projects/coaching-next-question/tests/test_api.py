import pytest
from fastapi.testclient import TestClient

from nextquestion.api import app

client = TestClient(app)


def test_health():
    assert client.get("/health").status_code == 200


def test_first_screen_and_files_are_served():
    assert "What do you ask next?" in client.get("/").text
    assert client.get("/static/app.js").status_code == 200


def test_three_leaders_each_with_a_record():
    leaders = client.get("/api/leaders").json()
    assert [x["id"] for x in leaders] == ["nadia", "tom", "ines"]
    for leader in leaders:
        record = client.get(f"/api/leaders/{leader['id']}/record").json()
        assert len(record["changes"]) == 40 and record["calendar"] and record["told"]


def test_a_conversation_grows_one_choice_at_a_time():
    url = "/api/leaders/nadia/talk"
    assert len(client.get(url).json()["turns"]) == 0
    one = client.get(url, params={"choices": "a"}).json()
    assert len(one["turns"]) == 1 and len(one["options"]) == 3 and "note" not in one
    three = client.get(url, params={"choices": "abc"}).json()
    assert three["options"] == [] and three["note"] and three["later"]


@pytest.mark.parametrize("choices", ["d", "abca", "a,b", "<script>"])
def test_a_choice_that_does_not_exist_is_refused(choices):
    assert client.get("/api/leaders/nadia/talk", params={"choices": choices}).status_code == 422


def test_an_unknown_leader_is_not_found():
    assert client.get("/api/leaders/nobody/talk").status_code == 404
    assert client.get("/api/leaders/nobody/record").status_code == 404
