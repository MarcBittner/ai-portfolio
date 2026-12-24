import pytest

from callread import desk as d
from callread.desk import Draft, Feature, Refused, State, calls, desk, judge, own, release, teams, version
from callread.reading import BadCall, Fact, Found, Read, by_phrases, hide_cards, lines_of, verified
from callread.rules import BadRule, answer, parse

FACTS = {"a", "b", "c"}


def says(rule, **values):
    return answer(parse(rule, FACTS), values)


@pytest.mark.parametrize("rule, values, want", [
    ("a and not b", {"a": True, "b": False}, True),
    ("a and not b", {"a": True, "b": True}, False),
    ("a or b and c", {"a": True, "b": False, "c": False}, True),
    ("(a or b) and c", {"a": True, "b": False, "c": False}, False),
    ("not (a or b)", {"a": False, "b": False}, True),
    ("NOT a", {"a": False}, True),
    # An unknown fact only matters when the rest does not settle the rule.
    ("a and b", {"a": None, "b": False}, False),
    ("a and b", {"a": None, "b": True}, None),
    ("a or b", {"a": None, "b": True}, True),
    ("a or b", {"a": None, "b": False}, None),
    ("not a", {"a": None}, None),
])
def test_rules_worked_by_hand(rule, values, want):
    assert says(rule, **values) is want


@pytest.mark.parametrize("rule, part", [
    ("", "Write a rule"), ("a and", "too early"), ("a b", "not expected"), ("(a", "closing bracket"), ("a)", "not expected"),
    ("and a", "missing before"), ("pets", "no fact “pets”"), ("a & b", "cannot be used"), ("a" * 301, "300"),
    ("(" * 40 + "a" + ")" * 40, "too many brackets"), ("not " * 60 + "a", "too many brackets"),
])
def test_a_bad_rule_says_what_is_wrong(rule, part):
    with pytest.raises(BadRule, match=part):
        parse(rule, FACTS)


def test_card_numbers_go_and_other_numbers_stay():
    assert hide_cards("It's 4242 4242 4242 4242, thanks") == "It's [card number removed], thanks"
    assert hide_cards("4242-4242-4242-4242") == "[card number removed]"
    # An expiry date or a security code right behind the number must not hide it.
    assert hide_cards("4242 4242 4242 4242 12/28") == "[card number removed] 12/28"
    assert hide_cards("4242 4242 4242 4242 1228 123") == "[card number removed] 1228 123"
    assert hide_cards("call 555 4242.4242.4242.4242.") == "call 555 [card number removed]."
    for kept in ("1,450 dollars", "call 555 010 0199", "order 1234 5678 9012 3456"):
        assert hide_cards(kept) == kept
    assert not any("4242" in x.text for c in calls() for x in c.lines)


def test_pasted_calls_are_read_line_by_line():
    got = lines_of("Agent: Hello\n there\n\nCUSTOMER: hi\nC: again")
    assert [(x.who, x.text) for x in got] == [("agent", "Hello there"), ("caller", "hi"), ("caller", "again")]
    for bad, part in (("", "Paste a call"), ("hello", "Start each line"), ("A: x\n" * 121, "120 lines"), ("A: " + "x" * 12_001, "characters")):
        with pytest.raises(BadCall, match=part):
            lines_of(bad)


def test_a_long_line_is_read_to_its_end():
    line = lines_of("Agent: " + "well " * 1000 + "you're booked for Monday")[0]
    assert line.text.endswith("Monday")


LINES = lines_of("Agent: You’re all set for Monday.\nCaller: Do not call me again. You're all set for that, right?")
TIME = Fact(name="agreed_time", by="agent", question="A time was agreed", says=["you're all set for"])
STOP = Fact(name="no_contact", by="caller", question="No more contact", says=["do not call me"])


def test_phrases_need_the_right_speaker_and_respect_the_exceptions():
    got = by_phrases(LINES, [TIME, STOP]).facts
    assert (got["agreed_time"].line, got["no_contact"].line) == (0, 1)
    assert by_phrases(LINES[1:], [TIME]).facts["agreed_time"].value is False
    assert by_phrases(LINES, [TIME.model_copy(update={"unless": ["monday"]})]).facts["agreed_time"].value is False


@pytest.mark.parametrize("found, want, note", [
    (Found(value=True, line=0, quote="all set for Monday"), True, ""),
    (Found(value=True, line=0, quote="see you Monday"), None, "not in the call"),
    (Found(value=True, line=1, quote="You're all set"), None, "agent did not say"),
    (Found(value=True, line=99, quote="all set"), None, "not in the call"),
    (Found(value=True, line=0, quote=""), None, "not in the call"),
    (Found(value=False), False, ""),
    (None, None, "no answer"),
])
def test_a_model_yes_needs_its_quote(found, want, note):
    read = Read(by="model", facts={"agreed_time": found} if found else {})
    got = verified(read, LINES, [TIME]).facts["agreed_time"]
    assert got.value is want and note in got.note
    assert verified(verified(read, LINES, [TIME]), LINES, [TIME]).facts["agreed_time"] == got


def test_a_model_cannot_wave_away_a_no_contact_wish():
    got = verified(Read(by="model", facts={"no_contact": Found(value=False)}), LINES, [STOP]).facts["no_contact"]
    assert got.value is None and got.line == 1


def rows(state):
    return {r["id"]: r for r in judge(state, state.draft)["rows"]}


def test_the_story_of_the_sample():
    first = State(draft=version("1"))
    got = rows(first)
    assert [got[i]["verdict"] for i in ("ads", "score", "forecast", "followup", "live")] == ["ready"] * 3 + ["blocked", "outside"]
    assert (got["ads"]["own"]["right"], got["ads"]["shared"]["right"]) == (20, 22)
    # As many calls right as before is not enough when one of the mistakes is a text to someone who said stop.
    assert got["followup"]["own"]["right"] == got["followup"]["shared"]["right"] == 21
    assert got["followup"]["shared"]["never"] == [11]
    moved = release(first)
    assert moved.on == ["ads", "forecast", "score"] and moved.draft is None

    second = moved.model_copy(update={"draft": version("2")})
    got = rows(second)
    assert got["ads"]["lost"] == [9, 18, 22] and got["forecast"]["lost"] == [9, 22] and got["score"]["verdict"] == "keeps"
    assert got["followup"]["verdict"] == "ready"
    with pytest.raises(Refused, match="Ad reporting and Revenue forecast"):
        release(second)

    done = release(moved.model_copy(update={"draft": version("3")}))
    assert done.on == ["ads", "followup", "forecast", "score"]
    assert [rows(done.model_copy(update={"draft": version("3")}))[i]["shared"]["right"] for i in ("ads", "score", "forecast", "followup")] == [24, 23, 24, 24]


def test_an_older_version_cannot_take_back_what_teams_rely_on():
    done = release(State(draft=version("3")))
    with pytest.raises(Refused, match="Follow-up texts"):
        release(done.model_copy(update={"draft": version("1")}))


def test_an_unsure_answer_that_turns_into_a_forbidden_yes_is_named():
    """Unsure before, a text to somebody who refused contact now: no right call is lost, and it still breaks."""
    live = version("3")
    quote = lambda n, i, q: {n: Found(value=True, line=i, quote=q)}
    no = {f.name: Found(value=False) for f in live.facts}
    price = quote("price_given", 2, "5,900 dollars")
    live.reads = {"11": Read(by="model", facts={**no, **price})}
    state = State(live=live, on=["followup"], draft=version("1"))
    got = rows(state)["followup"]
    assert got["verdict"] == "breaks" and 11 in got["lost"] and "11" in got["why"]


def test_a_new_feature_is_protected_like_a_team():
    live = release(State(draft=version("3")))
    live = live.model_copy(update={"features": [Feature(name="Call-back list", rule="callback_wanted and not agreed_time")]})
    assert desk(live)["live"]["rows"][-1]["shared"]["right"] == 24
    facts = [f.model_copy(update={"says": ["ring me"]}) if f.name == "callback_wanted" else f for f in live.live.facts]
    got = judge(live, Draft(facts=facts))
    assert "Call-back list" in got["broken"] and got["rows"][-1]["lost"] == [9, 18, 22]


def test_a_feature_alone_moves_nobody():
    s = State(draft=version("1"), features=[Feature(name="Call-back list", rule="callback_wanted")])
    assert judge(s, s.draft)["rows"][-1]["verdict"] == "keeps" and release(s).on == ["ads", "forecast", "score"]


def test_the_disagreements():
    got = desk(State())
    assert len(got["apart"]) == 12 and got["meaning"] == [1, 5, 13, 15, 16, 19]
    assert all(own(t)["right"] == 24 - len(t["own_wrong"]) for t in teams())


def test_the_bill_by_hand(monkeypatch):
    monkeypatch.setattr(d.model, "prompt", lambda facts: "x" * 400)
    s = State(calls_day=1_000_000, call_tokens=1000)
    # Ads 1,700 in at 2.50 and 60 out at 10. Scoring 2,400 and 180. Forecast 1,500 at 1.25 and 40 at 5.
    # Follow-up 1,900 and 60. Routing 1,300 at 0.15 and 10 at 0.60.
    own_bill = {"ads": 4850, "score": 7800, "forecast": 2075, "followup": 2675, "live": 201}
    assert d.money(s, [], []) == pytest.approx(sum(own_bill.values()))
    # Shared: 1,100 in at 2.50, and 7 facts of 30 tokens out at 10.
    assert d.money(s, version("1").facts, ["ads"]) == pytest.approx(2750 + 2100 + sum(own_bill.values()) - 4850)


def test_the_bill_shown_adds_up():
    got = desk(State(draft=version("1")))
    lines = {x["name"]: x["day"] for x in got["bill"]["lines"]}
    shared = lines.pop("Shared read, 7 facts")
    assert sum(lines.values()) == pytest.approx(got["bill"]["today"])
    assert shared + lines["Follow-up texts"] + lines["Live routing"] == pytest.approx(got["draft"]["bill"])


def test_a_version_needs_all_facts():
    with pytest.raises(Refused, match="exactly these facts"):
        judge(State(), Draft(facts=version("1").facts[:-1]))
    with pytest.raises(Refused):
        desk(State(on=["ads"]))
