import httpx
import pytest

from launchcall import note

HELD = dict(client="Larkmoor Grocers", work="Shopper help agent", decision="holds", promised="2027-02-08",
            launch="2027-02-08", others=["Corvane Motors", "Brackwater Bank"], ready=["Order status", "Refunds"],
            held=[dict(name="Complaints", passed=70, bar=90, cases=40)], checked=[])
MOVED = dict(client="Osterfield Sport", work="Brand design system", decision="moves", promised="2027-03-12",
             launch="2027-03-15", others=[], ready=[], held=[], checked=[])
GOOD = ("Subject: Shopper help agent on 8 February\n\nHello,\n\nThe agent launches on 8 February. Complaints stay with "
        "your own team for now: the agent got 70% of 40 test cases right, and we agreed on 90%. "
        "Can you confirm this by Friday?")


def facts(**over):
    return note.Facts(**{**HELD, **over})


def failed(text, f=None):
    return [c["rule"] for c in note.check(text, f or facts()) if not c["ok"]]


def every_kind():
    part = dict(name="Skin claims", passed=93, bar=98, cases=100)
    yield facts()
    yield note.Facts(**MOVED)
    yield facts(held=[], checked=[part])
    yield facts(checked=[part], decision="moves", launch="2027-03-01")
    yield facts(held=[], ready=[])
    yield facts(decision="none", launch=None, held=[], waiting=[part])
    yield facts(decision="none", launch=None, held=[], waiting=[])


@pytest.mark.parametrize("f", list(every_kind()))
def test_the_rule_based_note_passes_its_own_checks(f):
    assert failed(note.plain(f), f) == []


def test_a_held_part_that_passed_is_not_called_unready():
    text = note.plain(facts(held=[dict(name="Refunds", passed=91, bar=90, cases=80)], ready=[]))
    assert "not ready" not in text and "without Refunds" in text
    assert "Complaints is not ready" in note.plain(facts())


def test_a_launch_with_rounds_to_go_is_on_course_and_not_promised():
    assert "on course" in note.plain(facts(held=[], ready=[]))


def test_a_name_may_hold_a_word_that_the_checks_look_for():
    f = facts(client="Perfect Skincare", work="Capacity planner", held=[], ready=["Guarantee questions"])
    assert failed(note.plain(f), f) == []
    f = facts(held=[dict(name="Complaints", passed=70, bar=90, cases=1_000_000)])
    assert failed(note.plain(f), f) == []


def test_a_good_note_passes():
    assert failed(GOOD) == []


@pytest.mark.parametrize("text, rule", [
    (GOOD.replace("8 February", "9 February"), "date"),
    (GOOD.replace("on 8 February", "soon"), "date"),
    (GOOD + " It launches Tuesday 8 February.", "date"),
    (GOOD.replace("Complaints stay", "One topic stays"), "parts"),
    (GOOD + " We fixed 312 errors.", "numbers"),
    (GOOD + " We fixed eleven errors.", "numbers"),
    (GOOD + " CORVANE motors comes first this month.", "clients"),
    (GOOD + " We are short of engineers and will book a freelancer.", "studio"),
    (GOOD + " This saves $48,000.", "studio"),
    (GOOD + " We guarantee it.", "promise"),
    (GOOD + " It is right 100 per cent of the time.", "promise"),
    (GOOD.replace("Can you confirm this by Friday?", "Thank you."), "ask"),
    ("Hi", "length"),
])
def test_a_wrong_note_is_caught(text, rule):
    assert rule in failed(text)


def test_dates_may_be_written_the_american_way():
    assert failed(GOOD.replace("8 February", "February 8")) == []
    assert "date" in failed(GOOD.replace("on 8 February", "on February 18"))


def test_without_a_gateway_rules_write_and_say_so(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    out = note.write(facts())
    assert out["by"] == "rules" and "No language model is connected" in out["why"]


def test_a_dead_gateway_falls_back(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    out = note.write(facts())
    assert out["by"] == "rules" and "did not answer" in out["why"]
    assert all(c["ok"] for c in out["checks"])


def test_a_model_note_that_fails_a_check_is_replaced():
    out = note.write(facts(), ask=lambda f: GOOD + " Corvane Motors needs the team first.")
    assert out["by"] == "rules" and "Corvane" not in out["text"]
    assert "another client" in out["why"]


def test_a_model_note_that_passes_is_used():
    out = note.write(facts(), ask=lambda f: GOOD)
    assert out["by"] == "model" and out["text"] == GOOD


@pytest.mark.parametrize("answer", [[], {"choices": []}, {"choices": [{"message": {"content": None}}]}, "x"])
def test_a_malformed_answer_falls_back(monkeypatch, answer):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway")
    monkeypatch.setattr(httpx, "post", lambda url, **k: httpx.Response(200, json=answer, request=httpx.Request("POST", url)))
    assert note.write(facts())["by"] == "rules"


def test_the_model_never_gets_the_other_clients(monkeypatch):
    sent = {}

    def post(url, json, **k):
        sent.update(json)
        return httpx.Response(200, json={"choices": [{"message": {"content": GOOD}}]}, request=httpx.Request("POST", url))

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway/")
    monkeypatch.setattr(httpx, "post", post)
    assert note.write(facts())["by"] == "model"
    assert "Larkmoor" in str(sent) and "Corvane" not in str(sent) and "Brackwater" not in str(sent)


def test_calls_to_the_model_are_capped(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    monkeypatch.setattr(note, "MAX_CALLS_PER_HOUR", 0)
    assert note.write(facts())["by"] == "rules"
