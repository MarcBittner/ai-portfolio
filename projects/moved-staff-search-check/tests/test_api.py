import json

from fastapi.testclient import TestClient

from companysearch.api import app

client = TestClient(app)


def test_health():
    assert client.get("/health").status_code == 200


def test_page_and_its_files_are_served():
    assert "Bring the readers up to date" in client.get("/app.js").text
    assert "<h1>" in client.get("/").text


def test_two_visitors_do_not_see_each_others_changes():
    fixed = client.get("/api/check", params={"change": "move", "updated": "true"}).json()
    other = client.get("/api/check", params={"change": "move"}).json()
    assert fixed["current"]["seen_closed"] == [] and len(other["current"]["seen_closed"]) == 12


def test_a_bad_change_is_a_422_not_a_server_error():
    assert client.get("/api/check", params={"change": "x" * 500}).status_code == 422


def test_import_file_is_one_json_object_per_document():
    lines = client.get("/api/import-file", params={"change": "move"}).text.splitlines()
    assert len(lines) == 24
    assert all({"id", "content", "acl_info"} <= set(json.loads(x)) for x in lines)


def test_no_answer_carries_a_null():
    for updated in ("false", "true"):
        assert "null" not in client.get("/api/check", params={"change": "unshare", "updated": updated}).text
