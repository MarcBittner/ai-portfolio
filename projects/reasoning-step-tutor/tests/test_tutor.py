from fractions import Fraction

import pytest
from fastapi.testclient import TestClient

from tutor import auth, hints
from tutor.api import app
from tutor.checker import analyze
from tutor.expr import ParseError, parse_equation, solset
from tutor.problems import PROBLEMS
from tutor.store import Store

client = TestClient(app)


def token(name, role):
    return {"authorization": "Bearer " + client.post("/api/login", json={"name": name, "role": role}).json()["token"]}


def test_parse_and_solve():
    s = parse_equation("3(x - 2) + 4 = 2x + 9")
    assert s == (3, -2, 2, 9)
    assert solset(s) == ("one", Fraction(11))
    assert parse_equation("x/3 + 2 = 5") == (Fraction(1, 3), 2, 0, 5)
    assert parse_equation("7 - 2(x + 1) = 3x - 5") == (-2, 5, 3, -5)


@pytest.mark.parametrize("bad", ["x + 1", "x = = 2", "x*x = 4", "2 = ", "x = 1 +"])
def test_parse_errors(bad):
    with pytest.raises(ParseError):
        parse_equation(bad)


@pytest.mark.parametrize("p", PROBLEMS, ids=lambda p: p["id"])
def test_samples(p):
    slip, good = p["samples"]
    assert analyze(p["text"], good["steps"])["solved"]
    r = analyze(p["text"], slip["steps"])
    assert not r["solved"] and r["first_error"]


def test_named_misconceptions():
    want = {"p1": "partial_distribution", "p2": "move_no_flip", "p3": "one_sided",
            "p4": "move_no_flip", "p5": "partial_division", "p6": "partial_distribution"}
    for p in PROBLEMS:
        assert analyze(p["text"], p["samples"][0]["steps"])["first_error"]["misconception"] == want[p["id"]]


def test_carried_slip_and_unreadable():
    r = analyze("5x - 7 = 2x + 8", ["7x - 7 = 8", "7x = 15"])
    assert [s["status"] for s in r["steps"]] == ["wrong", "ok_given_error"]
    assert analyze("5x - 7 = 2x + 8", ["3x - 7 ="])["steps"][0]["status"] == "unreadable"
    assert analyze("5x - 7 = 2x + 8", ["3x - 7 = 8"])["unfinished"]


def test_hint_guard():
    assert hints.check_hint("What happens to the sign of 2x when it moves?", "5") is None
    assert hints.check_hint("The answer is x = 5.", "5")
    assert hints.check_hint("Try again", "5") == "not a question"
    assert hints.check_hint("The correct line should be 3x = 15, right?", "5")


def test_hint_fallbacks():
    mk = lambda c: hints.make_hint("p", "a", "b", "move_no_flip", "d", "5", "v", True, complete=c)  # noqa: E731
    assert mk(lambda *_: ("Which operation cancels 2x on both sides?", "free", "Gemma"))["source"] == "model"
    leak = mk(lambda *_: ("So x = 5, see?", "free", "Gemma"))
    assert leak["source"] == "template" and "rejected" in leak["note"]
    assert mk(lambda *_: None)["source"] == "template"
    assert hints.make_hint("p", "a", "b", "move_no_flip", "d", "5", "v", False)["note"] == "model switched off"


def test_auth_tokens():
    t = auth.issue("Ana", "student")
    assert auth.verify(t) == ("Ana", "student")
    assert auth.verify(t.replace("student", "teacher")) is None
    assert auth.verify("x.y.z") is None
    with pytest.raises(ValueError):
        auth.issue("Ana", "root")


def test_rbac_over_http():
    assert client.get("/api/class").status_code == 401
    assert client.get("/api/class", headers=token("Ana", "student")).status_code == 403
    assert client.post("/api/check", json={"problem_id": "p1", "steps": []}, headers=token("Tia", "teacher")).status_code == 403
    assert client.get("/api/class", headers=token("Tia", "teacher")).status_code == 200


def test_check_flow_updates_mastery_and_log():
    h = token("Zed", "student")
    body = {"problem_id": "p2", "steps": ["7x - 7 = 8"], "use_model": False}
    r = client.post("/api/check", json=body, headers=h).json()
    assert r["first_error"]["misconception"] == "move_no_flip" and r["hint"]["source"] == "template"
    assert r["mastery"]["inverse_ops"] < 0.5
    ok = client.post("/api/check", json={"problem_id": "p2", "steps": PROBLEMS[1]["samples"][1]["steps"], "use_model": False}, headers=h).json()
    assert ok["solved"] and ok["next"] and ok["mastery"]["inverse_ops"] > r["mastery"]["inverse_ops"]
    me = client.get("/api/me", headers=h).json()
    assert me["attempts"] == 2 and me["solved"] == 1 and me["misconceptions"] == {"move_no_flip": 1}


def test_rebuild_matches_live():
    r = client.post("/api/rebuild", headers=token("Tia", "teacher")).json()
    assert r["identical"] and r["replayed"] > 0
    ev = client.get("/api/events", headers=token("Tia", "teacher")).json()
    assert all(c["lag"] == 0 for c in ev["consumers"].values())


def test_store_migrations_and_idempotent_drain():
    s = Store()
    assert s.version == 3
    s.migrate()
    assert s.version == 3
    s.publish("attempts", "A", {"outcomes": {"division": True}, "solved": True})
    assert s.drain() == 2
    assert s.drain() == 0
    assert s.mastery("A")["division"] == pytest.approx(0.575)


def test_validation_and_ops():
    h = token("Ana", "student")
    assert client.post("/api/check", json={"problem_id": "nope", "steps": []}, headers=h).status_code == 404
    assert client.post("/api/check", json={"problem_id": "p1", "steps": ["x" * 81]}, headers=h).status_code == 422
    assert client.get("/health").json()["ok"]
    assert "tutor_checks" in client.get("/metrics").text or client.get("/metrics").status_code == 200


def test_gateway_retries_busy(monkeypatch):
    import io
    import json as _json
    import urllib.error

    calls = []

    class Resp(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def fake(req, timeout=0):
        calls.append(1)
        if len(calls) == 1:
            raise urllib.error.HTTPError("u", 429, "busy", {}, io.BytesIO(b"{}"))
        return Resp(_json.dumps({"x_tier": "fallback", "x_label": "q",
                                 "choices": [{"message": {"content": "Why?"}}]}).encode())

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr(hints.urllib.request, "urlopen", fake)
    monkeypatch.setattr(hints.time, "sleep", lambda s: None)
    assert hints.gateway_hint("p", "v") == ("Why?", "fallback", "q")
    assert len(calls) == 2
