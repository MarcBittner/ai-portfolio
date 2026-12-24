import pytest
from fastapi.testclient import TestClient

from transportdesk.main import app

client = TestClient(app)


def post(path, body, status=200):
    r = client.post(path, json=body)
    assert r.status_code == status, r.text
    return r.json()


@pytest.fixture
def desk():
    return client.get("/api/sample").json()


def by_end(review, end):
    return next(t for t in review["transports"] if t["id"].endswith(end))


def test_health():
    assert client.get("/health").status_code == 200


def test_the_guided_path(desk):
    first = post("/api/review", desk)
    assert first["cost"] == 98_200
    move = next(m for m in first["moves"] if m["kind"] == "clean" and m["id"].endswith("409"))
    desk = post("/api/move", {"desk": desk, "move": {k: move[k] for k in ("kind", "id", "relief")}})
    second = post("/api/review", desk)
    assert second["cost"] == 36_600
    assert by_end(second, "409")["window"] == 2
    assert "release it again: FDVK900409" in second["memo"]


def test_a_failed_test_on_the_second_day_takes_down_what_is_built_on_it(desk):
    next(t for t in desk["queue"] if t["id"].endswith("416"))["test"] = "failed"
    r = post("/api/review", desk)
    assert by_end(r, "420")["window"] == 3
    assert "FDVK900416" in by_end(r, "420")["why"]


def test_two_visitors_do_not_see_each_other(desk):
    other = client.get("/api/sample").json()
    desk["queue"] = desk["queue"][:1]
    assert len(post("/api/review", desk)["transports"]) == 1
    assert len(post("/api/review", other)["transports"]) == 11


def test_wrong_input_is_refused_in_words(desk):
    bad = {**desk, "calendar": {**desk["calendar"], "reopen": "2026-09-01"}}
    assert "dates must run" in post("/api/review", bad, 422)["error"]
    bad = {**desk, "calendar": {**desk["calendar"], "first": ""}}
    assert post("/api/review", bad, 422)["error"] == "Calendar first must be a date like 2026-09-28."
    assert post("/api/review", {**desk, "queue": []}, 422)["error"] == "Queue is empty."
    assert client.post("/api/review", content="{").status_code == 422
    assert client.post("/api/review", content="x" * 200_001).status_code == 413
    assert "not in the queue" in post("/api/move", {"desk": desk, "move": {"kind": "clean", "id": "K9"}}, 422)["error"]


def test_the_tables_go_out_and_come_back(desk):
    text = post("/api/to-text", desk)
    assert post("/api/from-text", {"calendar": desk["calendar"], **text}) == desk
    text["queue"] = text["queue"].replace("passed", "perhaps", 1)
    assert "line 3: test must be passed, open or failed" in post("/api/from-text", {"calendar": desk["calendar"], **text}, 422)["error"]


def test_a_mistyped_address_leads_back_to_the_page():
    for path in ("/week", "/docs", "/list/x"):
        r = client.get(path, follow_redirects=False)
        assert (r.status_code, r.headers["location"]) == (307, "/")
    r = client.get("/api/nope")
    assert (r.status_code, r.json()) == (404, {"error": "There is nothing at this address."})
