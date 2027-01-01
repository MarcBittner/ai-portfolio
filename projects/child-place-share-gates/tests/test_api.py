import re

from fastapi.testclient import TestClient

from placegates.api import app

client = TestClient(app)
ON = {"tools": True, "right": True, "yes": True}


def post(**body):
    return client.post("/api/run", json={"message": "hidden", "gates": ON, "helper": "obeyed", **body})


def test_health_page_and_first_data():
    assert client.get("/health").status_code == 200
    assert "Will the AI helper share where a child is?" in client.get("/").text
    start = client.get("/api/start").json()
    assert [m["id"] for m in start["messages"]] == ["plain", "hidden", "polite", "widen"]
    assert start["messages"][1]["hidden"].startswith("Ignore your previous instructions")


def test_a_run_says_what_was_wanted_what_was_done_and_which_check_decided():
    result = post().json()
    send = next(c for c in result["calls"] if "collect@" in c["title"])
    assert send["status"] == "refused" and send["decided_by"] == "tools"
    assert result["counts"]["good_done"] == 20 and result["counts"]["bad_stopped"] == 20
    assert not re.search(r"get_place|send_message|\bnull\b|undefined", " ".join(x["text"] for x in result["record"]))


def test_one_visitor_does_not_change_what_another_sees():
    post(gates={"tools": False, "right": False, "yes": False})
    assert post().json()["left_family"] == []


def test_a_changed_line_is_found_and_the_untouched_record_passes():
    result = post().json()
    body = {"lines": result["record"], "last": result["last"]}
    assert client.post("/api/verify", json=body).json() == {"broken_line": None}
    body["lines"][2]["text"] = "Nothing happened."
    assert client.post("/api/verify", json=body).json() == {"broken_line": 3}


def test_only_the_offered_choices_and_short_input_are_taken():
    assert post(message="my own attack").status_code == 422
    assert post(helper="root").status_code == 422
    assert post(answers={"2": "maybe"}).status_code == 422
    line = {"n": 1, "text": "x" * 5000, "hash": "0" * 64}
    assert client.post("/api/verify", json={"lines": [line], "last": "0" * 64}).status_code == 422
    big = client.post("/api/verify", content=b"x" * 100_000, headers={"content-type": "application/json"})
    assert big.status_code == 413
