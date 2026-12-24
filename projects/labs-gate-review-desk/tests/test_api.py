import copy

import pytest
from fastapi.testclient import TestClient

from helpers import bet, log, review
from labsgate import notes
from labsgate.engine import plan
from labsgate.main import app

c = TestClient(app)


@pytest.fixture
def q():
    return c.get("/api/sample").json()["review"]


def post(q, status=200):
    r = c.post("/api/review", json=q)
    assert r.status_code == status, r.text
    return r.json()


def by_id(p):
    return {b["id"]: b["decision"] for b in p["bets"]}


def test_health():
    assert c.get("/health").json() == {"status": "ok"}


def test_the_guided_path(q):
    p = post(q)
    assert by_id(p) == {"submission": "transfer", "safety": "transfer", "invoice": "scale", "amendment": "wait", "protocols": "continue",
                        "contracts": "continue", "deviations": "stop", "medical": "stop", "literature": "stop"}
    assert p["headline"] == "8 squads ask to move on. 3 can go, 1 passed but waits for people, 2 get more time and 3 should stop."
    assert p["net"] == pytest.approx(4.60e6, abs=1e4) and p["change"] is None

    longer = post({**q, "calls": {"deviations": "continue"}})
    assert (longer["pushed_out"], longer["brought_in"]) == (["submission"], ["amendment"])
    assert "Submission document check no longer fits" in longer["change"] and "$1.3M a year less" in longer["change"]

    hired = copy.deepcopy(q)
    hired["hubs"]["west"]["validation"] += 1
    assert by_id(post(hired))["amendment"] == "transfer"

    owned = copy.deepcopy(q)
    next(b for b in owned["bets"] if b["id"] == "medical")["squad_logins"] = []
    medical = next(b for b in post(owned)["bets"] if b["id"] == "medical")
    assert (medical["kept"], medical["cases"]) == (271, 328)


def test_two_visitors_do_not_meet(q):
    post({**q, "calls": {"deviations": "continue"}})
    assert by_id(post(q))["deviations"] == "stop"


@pytest.mark.parametrize(("line", "says"), [
    ("9,ghost,u1,kept,1", "not in the list of bets"), ("x,safety,u1,kept,1", "whole number"), ("9,safety,u1,maybe,1", "kept or reworked"),
    ("9,safety,u1,kept,-1", "0 or more"), ("9,safety,u1,kept,nan", "0 or more"), ("9,safety,,kept,1", "no person"),
    ("9,safety,u1,kept,1,2", "more cells"),
])
def test_a_bad_log_line_is_named(q, line, says):
    q["log"] = q["log"].split("\n")[0] + "\n1,safety,u1,kept,1\n" + line
    error = post(q, 422)["error"]
    assert "Line 3 of the log" in error and says in error


def test_empty_and_wrong_input(q):
    assert post({**q, "log": ""}, 422)["error"] == "The log is empty."
    assert "no column week" in post({**q, "log": "a,b\n1,2"}, 422)["error"]
    q["bets"][0]["bar"] = 140
    assert post(q, 422)["error"] == "Submission document check, Bar: must be at most 99."
    assert c.post("/api/review", content="{", headers={"content-type": "application/json"}).status_code == 422
    assert c.post("/api/review", content=b"x" * 1_600_000).status_code == 413


def test_bets_survive_the_table(q):
    text = c.post("/api/bets-to-csv", json={"bets": q["bets"]}).json()["csv"]
    assert c.post("/api/bets-from-csv", json={"csv": text}).json()["bets"] == q["bets"]
    tabbed = text.replace(",", "\t")
    assert c.post("/api/bets-from-csv", json={"csv": tabbed}).json()["bets"] == q["bets"]
    r = c.post("/api/bets-from-csv", json={"csv": text.replace(",west,", ",north,", 1)})
    assert r.status_code == 422 and "Line 2" in r.json()["error"] and "Hub" in r.json()["error"]


GOOD = ("Medical question answers stops today. That is the decision of the gate review. People outside the squad kept 97 of 148 answers, "
        "and even the high end of the range, 71.6%, is under the 80% bar. The squad is free for other work from today.")


@pytest.mark.parametrize(("text", "why"), [
    (GOOD, None),
    (GOOD.replace("97", "137"), "137"),
    (GOOD.replace("stops today", "did not convince everyone"), "does not open with the decision"),
    (GOOD.replace("stops today", "does not stop today"), "does not open with the decision"),
    (GOOD + " You will move to product next quarter.", "not the decision"),
    (GOOD + " You can continue in the meantime.", "not the decision"),
    (GOOD.replace("Medical question answers", "The project"), "does not name"),
    ("Stop.", "it has 1 words"),
])
def test_the_model_is_checked(q, text, why, monkeypatch):
    monkeypatch.setattr(notes, "gateway", lambda: lambda _: text)
    n = c.post("/api/note", json={"review": q, "bet": "medical"}).json()
    if why is None:
        assert n == {"text": text, "source": "model", "why_not": None}
    else:
        assert n["source"] == "rules" and why in n["why_not"] and "97 of 148" in n["text"]


def test_without_a_model_and_with_a_dead_one(q, monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    n = c.post("/api/note", json={"review": q, "bet": "medical"}).json()
    assert n["source"] == "rules" and n["why_not"] is None
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    n = c.post("/api/note", json={"review": q, "bet": "medical"}).json()
    assert n["source"] == "rules" and n["why_not"] == "The model did not answer."
    assert c.post("/api/note", json={"review": q, "bet": "nope"}).status_code == 404


def test_the_fixed_message_passes_the_same_check():
    for calls in ({}, {"a": "stop"}, {"a": "continue"}):
        q = review([bet(name="Alpha")], [log("a", 180, 20)], calls=calls)
        r = plan(q).bets[0]
        f = notes.facts(q.bets[0], r, q)
        assert notes.problem(notes.template(f), f, r.decision) is None
