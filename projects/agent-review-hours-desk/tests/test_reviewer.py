"""The known-bug test: a catch must point at the planted line."""
import httpx
import pytest

from reviewhours import reviewer
from reviewhours.reviewer import CASES, Case, by_rules, grade, run, tally

BUG = Case("X-1", "Web", "t", "ts", (2,), "why", "a\nb\nc")
CLEAN = Case("X-2", "Web", "t", "ts", (), "clean", "a\nb")


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    reviewer.forget()


def test_grading():
    assert grade(BUG, 2) == "caught"
    assert grade(BUG, 3) == "wrong line"
    assert grade(BUG, 0) == "missed"
    assert grade(CLEAN, 0) == "clean"
    assert grade(CLEAN, 1) == "false alarm"


def test_a_flag_on_the_wrong_line_is_a_miss_in_the_count():
    rows = tally([{"case": BUG, "line": 3}, {"case": BUG, "line": 2}, {"case": CLEAN, "line": 1}])
    assert rows == {"Web": {"caught": 1, "missed": 1, "false_alarms": 1}}


def test_the_cases_are_sound():
    assert len(CASES) == 56 and len({c.id for c in CASES}) == 56
    for area in {c.area for c in CASES}:
        mine = [c for c in CASES if c.area == area]
        assert (len([c for c in mine if c.lines]), len([c for c in mine if not c.lines])) == (6, 2), area
    for c in CASES:
        lines = c.code.split("\n")
        assert all(1 <= n <= len(lines) and lines[n - 1].strip(" }") for n in c.lines), c.id


def test_the_fixed_rules_never_see_the_answer():
    for c in CASES:
        blind = Case(c.id, c.area, "", c.language, (), "", c.code)
        assert by_rules(blind) == by_rules(c)


def test_without_a_model_the_rules_answer_and_say_so():
    r = run()
    assert r["by"] == "rules" and "No language model" in r["why"]
    assert sum(a["caught"] + a["missed"] for a in r["areas"].values()) == 42


def answer_with(text):
    def post(url, **kw):
        return httpx.Response(200, json={"choices": [{"message": {"content": text(kw["json"]) if callable(text) else text}}]},
                              request=httpx.Request("POST", url))
    return post


def test_a_model_is_graded_by_the_same_code(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.test")
    monkeypatch.setattr(httpx, "post", answer_with(
        lambda body: '{"findings": [%s]}' % ",".join(
            '{"id": "%s", "line": 1, "reason": "looks odd"}' % c.id for c in CASES if f"### {c.id}\n" in body["messages"][1]["content"])))
    r = run()
    assert r["by"] == "model"
    # Line 1 is never the planted line, so flagging everything catches nothing.
    assert sum(a["caught"] for a in r["areas"].values()) == 0
    assert sum(a["false_alarms"] for a in r["areas"].values()) == 14


@pytest.mark.parametrize("text", ["sorry", "{}", '{"findings": 3}', '{"findings": [{"id": "RT-1", "line": 4, "reason": "x"}]}',
                                  '{"findings": [{"id": "RT-1", "line": "4"}]}', "[1]", "null"])
def test_a_reply_that_does_not_cover_the_cases_is_not_scored(monkeypatch, text):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.test")
    monkeypatch.setattr(httpx, "post", answer_with(text))
    r = run()
    assert r["by"] == "rules" and "not used" in r["why"]


@pytest.mark.parametrize("fault", [httpx.ConnectError("x"), httpx.ReadTimeout("x"), httpx.InvalidURL("x")])
def test_a_dead_gateway_falls_back(monkeypatch, fault):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.test")

    def post(*a, **k):
        raise fault
    monkeypatch.setattr(httpx, "post", post)
    r = run()
    assert r["by"] == "rules" and "did not answer" in r["why"]


def test_a_dead_gateway_is_left_alone_for_a_while(monkeypatch):
    """Otherwise each visitor in the queue waits for the full timeout again."""
    calls = []

    def post(*a, **k):
        calls.append(1)
        raise httpx.ReadTimeout("x")
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.test")
    monkeypatch.setattr(httpx, "post", post)
    first = run()
    asked = len(calls)
    second = run()
    assert len(calls) == asked and second["why"] == first["why"]
    monkeypatch.setattr(reviewer, "PAUSE", 0)
    run()
    assert len(calls) > asked
