from fastapi.testclient import TestClient

from storyreplay.agent import Flags, run
from storyreplay.brief import read
from storyreplay.checks import check
from storyreplay.main import app
from storyreplay.replay import replay, sessions, sign_test

ASK = ["Make a 60 second video about password safety. Mention phishing. No pricing.", "Make it shorter."]
FIXED = Flags(carry_brief=True, fit_by_words=True, recover=True)


def failed(messages, flags):
    done = run(messages, flags)
    return {c["key"] for c in check(done["asked"], done["scenes"]) if not c["passed"]}


def test_brief_is_read_and_follow_up_keeps_it():
    first, _ = read(ASK[0])
    after, changed = read(ASK[1], first)
    assert (first.seconds, first.must, first.never) == (60, ["phishing"], ["pricing"])
    assert (after.seconds, after.must, changed) == (36, ["phishing"], ["seconds"])


def test_live_agent_forgets_the_point_and_the_fix_keeps_it():
    assert "points" in failed(ASK, Flags())
    assert failed(ASK, FIXED) == set()


def test_voice_tool_error_is_traced_and_recovered():
    spanish = ["Make a 60 second video about data retention in Spanish. Mention backups."]
    assert "voice" in failed(spanish, Flags())
    trace = run(spanish, Flags(recover=True))["trace"]
    assert [c.ok for c in trace if c.tool == "choose_voice"] == [False, True]
    assert "voice" not in failed(spanish, Flags(recover=True))


def test_hooks_break_what_was_ruled_out():
    assert "banned" in failed(ASK[:1], Flags(punchy_hooks=True))


def test_sign_test_and_verdicts():
    assert sign_test(3, 0) == 0.25 and sign_test(10, 0) < 0.01 and sign_test(5, 5) == 1.0
    assert replay(Flags(), FIXED, 96)["overall"]["verdict"] == "better"
    assert replay(Flags(), Flags(), 96)["overall"]["verdict"] == "no change"
    assert replay(Flags(), Flags(punchy_hooks=True), 96)["decision"] == "Do not release"
    few = replay(Flags(), Flags(carry_brief=True), 6)
    assert few["decision"] == "Not proven yet"
    assert len(sessions(96)) == 96


def test_api_plans_checks_an_edit_and_refuses_bad_input():
    client = TestClient(app)
    body = client.post("/api/plan", json={"messages": ASK, "flags": FIXED.model_dump()}).json()
    assert all(c["passed"] for c in body["checks"])
    scenes = body["scenes"]
    scenes[0]["script"] += " Ask about pricing."
    edited = client.post("/api/check", json={"asked": body["asked"], "scenes": scenes}).json()
    assert not next(c for c in edited["checks"] if c["key"] == "banned")["passed"]
    bad = client.post("/api/plan", json={"messages": [""]})
    assert bad.status_code == 422 and "messages" in bad.json()["error"]
