import pytest

from lockcheck.script import ScriptError, parse, read_condition, sample

HEAD = "variables:\n    ok: mutable boolean = False\n"


def test_the_sample_is_read_in_full():
    s = parse(sample())
    assert s.start == "topic_selector" and list(s.topics) == ["topic_selector", "orders", "returns", "account"]
    assert s.unread == []
    move = {m.name: m for m in s.topics["account"].moves}
    assert move["change_address"].lock_text == "@variables.verified == True" and move["change_address"].line == 81
    assert move["verify_customer"].sets == {"verified": "@outputs.match"}
    assert s.topics["returns"].promises[0][1].startswith("Always verify")


@pytest.mark.parametrize("text, facts, holds", [
    ("@variables.a == True and @variables.n <= 200", {"a": True, "n": 200}, True),
    ("@variables.a == True and @variables.n <= 200", {"a": True, "n": 201}, False),
    ("not @variables.a or (@variables.n > 5)", {"a": True, "n": 6}, True),
    ('@variables.s != ""', {"s": ""}, False),
    ("@variables.a", {"a": True}, True),
    ("@variables.a is None", {"a": None}, True),
])
def test_conditions(text, facts, holds):
    assert read_condition(text, set(facts)).holds(facts) is holds


@pytest.mark.parametrize("text", ["@variables.a ==", "@variables.zz == True", "a == 1", "(@variables.a", "__import__('os')"])
def test_conditions_that_are_refused(text):
    with pytest.raises(ScriptError):
        read_condition(text, {"a"})


def test_code_that_could_change_the_answer_is_listed_as_not_read():
    s = parse(HEAD + """start_agent s:
    reasoning:
        instructions: ->
            if @variables.ok == True:
                run @actions.Pay
            | Hello
    after_reasoning:
        transition to @topic.other
topic other:
    reasoning:
        actions:
            end: @utils.escalate
""")
    assert [n for n, _ in s.unread] == [7, 9, 10]


@pytest.mark.parametrize("text, said", [
    ("", "no start_agent"),
    ("start_agent a:\n    reasoning:\n        actions:\n            x: @utils.transition to @topic.nope\n", "Line 4: there is no topic 'nope'"),
    ("start_agent a:\n    reasoning:\n        actions:\n            x: @actions.Nope\n", "Line 4: action 'Nope' is not declared"),
    ("start_agent a:\n\tdescription: \"x\"\n", "Line 2: use spaces"),
    ("start_agent a:\n    x: 1\ntopic a:\n    x: 1\n", "two topics are called 'a'"),
])
def test_faults_name_the_line(text, said):
    with pytest.raises(ScriptError, match=said):
        parse(text)


def test_a_note_after_a_condition_is_not_part_of_it():
    s = parse(sample().replace("available when @variables.verified == True", 'available when @variables.order_id != "#1"  # agreed'))
    assert s.topics["account"].moves[1].lock_text == '@variables.order_id != "#1"'
