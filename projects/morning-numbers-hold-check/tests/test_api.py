from fastapi.testclient import TestClient

from morninghold.api import app


def visitor():
    return TestClient(app)


def test_health_and_the_page():
    c = visitor()
    assert c.get("/health").status_code == 200
    assert "Which numbers can we use?" in c.get("/").text


def test_first_visit_marks_the_changed_file_and_shows_no_numbers():
    state = visitor().get("/api/state").json()
    assert [f["changed"] for f in state["files"]] == [False, True, False, False]
    assert state["teams"] == []


def test_the_guided_path():
    c = visitor()
    state = c.post("/api/check").json()
    assert state["sentence"].startswith("8 of 12 numbers are good")
    numbers = {n["key"]: n for t in state["teams"] for n in t["numbers"]}
    assert numbers["calls"]["night_words"] == "held, from Monday night"
    assert numbers["calls"]["path"][0] == ("Borrowers to call today reads who paid enough, "
                                           "and that reads the amount.")
    assert sum(n["night_words"] == "from Tuesday night" for n in numbers.values()) == 8
    assert "do not divide" in state["mixed_nights"].lower()
    first = c.post("/api/repair", json={"reading": "same"}).json()
    assert first["result"]["message"].startswith("$1,240.00 short of the bank. Nothing was loaded")
    assert "31 borrowers who had paid in full" in first["result"]["message"]
    second = c.post("/api/repair", json={"reading": "without_fee"}).json()
    assert second["result"]["message"] == ("Adds up to the cent. Loaded; all 12 numbers are good from last night.")
    assert second["mixed_nights"] == ""
    log = c.get("/api/log")
    assert "attachment" in log.headers["content-disposition"]
    assert [e["outcome"] for e in log.json()] == ["refused", "loaded"]


def test_two_visitors_do_not_see_each_other_and_reset_brings_back_the_first_visit():
    one, two = visitor(), visitor()
    first = one.get("/api/state").json()
    one.post("/api/check")
    one.post("/api/repair", json={"reading": "without_fee"})
    assert two.get("/api/state").json()["teams"] == []
    assert one.post("/api/reset").json() == first


def test_a_reading_that_does_not_exist_is_refused():
    assert visitor().post("/api/repair", json={"reading": "anything else"}).status_code == 422


def test_a_rebuilt_amount_is_not_called_as_agreed():
    client = TestClient(app)
    held = client.post("/api/check").json()
    assert "payments received: Monday night" in held["mixed_nights"]
    assert ". Late fees collected" in held["mixed_nights"]
    loaded = client.post("/api/repair", json={"reading": "without_fee"}).json()
    why = {n["key"]: n["why"] for t in loaded["teams"] for n in t["numbers"]}
    assert "rebuilt from amount_received" in why["calls"] and "arrived as agreed" not in why["calls"]
    assert "arrived as agreed" in why["owed"]
