from fastapi.testclient import TestClient

from drill_rep_film.api import app

client = TestClient(app)


def body(sid="session-0001", points=3):
    return {"id": sid, "drill": "serve-receive", "athlete": "Me", "duration": 10, "reps": [{"t": 1, "points": points, "missed": []}]}


def post(desk, b):
    return client.post("/api/sessions", json=b, headers={"X-Desk": desk})


def mine(desk):
    return [r for r in client.get("/api/sessions", headers={"X-Desk": desk}).json() if not r["sample"]]


def test_a_session_sent_twice_is_kept_once():
    assert post("desk-aaaa", body()).json()["duplicate"] is False
    again = post("desk-aaaa", body())
    assert again.status_code == 200 and again.json()["duplicate"] is True
    assert len(mine("desk-aaaa")) == 1


def test_the_same_id_with_other_reps_is_refused_and_the_first_stays():
    post("desk-bbbb", body())
    assert post("desk-bbbb", body(points=0)).status_code == 409
    assert mine("desk-bbbb")[0]["summary"]["pct"] == 100


def test_one_visitor_does_not_see_another():
    post("desk-cccc", body())
    assert mine("desk-dddd") == []


def test_change_is_against_the_last_set_of_the_same_athlete():
    post("desk-eeee", body("session-0001", 1))
    assert post("desk-eeee", body("session-0002", 3)).json()["summary"]["change"] == 67


def test_bad_input_is_refused_and_the_page_is_served():
    assert post("desk-ffff", body() | {"drill": "nope"}).status_code == 422
    assert post("x", body()).status_code == 422
    assert client.get("/health").json() == {"ok": True}
    assert "Drill Rep Film" in client.get("/").text
    for name in ("app.mjs", "reps.mjs", "film.mjs", "outbox.mjs", "tour.mjs"):
        assert "javascript" in client.get(f"/static/{name}").headers["content-type"]
