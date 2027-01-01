"""The page's requests: the three verdicts, the visitor's one change, the reset and a wrong request."""

import json

from fastapi.testclient import TestClient

from birthcheck.api import create_app


def client(built, tmp_path):
    path = tmp_path / "results.json"
    path.write_text(json.dumps(built, allow_nan=False))
    return TestClient(create_app(path))


def ask(app, member_from):
    return app.post("/api/check", json={"member_from": member_from}).json()


def test_health_and_first_screen(built, tmp_path):
    app = client(built, tmp_path)
    assert app.get("/health").status_code == 200
    assert "Check the three reports" in app.get("/").text
    assert sorted(app.get("/api/start").json()["claims"]) == ["A", "B", "C"]


def test_the_check_sends_holds_and_waits(built, tmp_path):
    rows = ask(client(built, tmp_path), "first_talk")["plans"]
    assert [r["label"] for r in rows] == ["Send it", "Hold it, the result is gone", "Too early to say"]
    helped, gone, small = rows
    assert helped["high"] < 0 and "fewer births in 100" in helped["sentence"]
    assert gone["held"]["next"].endswith("by Friday, January 8.")
    assert small["low"] < 0 < small["high"] and "member births would settle" in small["sentence"]
    assert all(r["held"] is None for r in (helped, small))


def test_one_choice_moves_all_three_and_says_what_moved(built, tmp_path):
    app = client(built, tmp_path)
    third, first = ask(app, "third_talk"), ask(app, "first_talk")
    assert first["moved"] == "" and "members fewer" in third["moved"]
    assert all(t["pairs"] < f["pairs"] for t, f in zip(third["plans"], first["plans"], strict=True))
    # One visitor's choice changes nothing for the next.
    assert ask(app, "first_talk") == first


def test_plan_b_shows_why_in_three_mothers(built, tmp_path):
    for how in ("signup", "first_talk", "third_talk"):
        m = ask(client(built, tmp_path), how)["mothers"]
        assert m["old_birth"] < m["joined"] < m["new_birth"] and m["old_birth"] < 37


def test_a_definition_that_does_not_exist_is_refused_and_the_next_request_works(built, tmp_path):
    app = client(built, tmp_path)
    assert app.post("/api/check", json={"member_from": "plan A only"}).status_code == 422
    assert app.post("/api/check", json={"member_from": "signup"}).status_code == 200
