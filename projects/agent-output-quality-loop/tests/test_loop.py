from fastapi.testclient import TestClient

from quality_loop.api import app
from quality_loop.checks import run_checks
from quality_loop.engine import history, propose, score_rules

c = TestClient(app)


def test_score_rises_with_each_context_version():
    scores = [h["score"] for h in history()]
    assert scores == sorted(scores) and scores[0] == 0 and scores[-1] == 100


def test_naive_split_fails_and_careful_passes():
    assert not score_rules([])["tasks"][0]["passed"]
    assert score_rules(["R1"])["tasks"][0]["passed"]


def test_gate_blocks_removing_a_guardrail():
    p = propose("v4", ["R2"], [])
    assert not p["shipped"] and p["lost"] == ["fee"]


def test_gate_ships_a_neutral_change():
    assert propose("v4", [], [])["shipped"]


def test_checks_flag_each_problem_with_a_line():
    src = 'def f(card, amount_cents, n):\n    x = amount_cents / n\n    key_secret = "abcdefgh1234"\n    try:\n        print(card)\n    except:\n        pass\n'
    kinds = {f["check"] for f in run_checks(src)}
    assert kinds == {"float-money", "hardcoded-secret", "log-sensitive", "bare-except"}


def test_checks_clean_code_and_syntax_error():
    assert run_checks("def f(a, b):\n    return divmod(a, b)\n") == []
    assert run_checks("def (")[0]["check"] == "syntax"


def test_api_paths():
    assert c.get("/health").json() == {"ok": True}
    assert "Agent output quality loop" in c.get("/").text
    assert c.get("/api/run/v3").json()["passed"] == 4
    assert c.get("/api/run/zz").status_code == 404
    assert c.post("/api/propose", json={"base": "v4", "remove": ["R4"]}).json()["shipped"] is False
    assert c.post("/api/review", json={"source": "x = 1"}).json()["findings"] == []
