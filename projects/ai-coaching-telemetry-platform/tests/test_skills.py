from coachtel.skills import rule_extract, validate


def sk(turns):
    return {s.skill: s.level for s in rule_extract(turns)}


def test_cues_count_distinct_sentences_and_cap():
    t = ["Our goal is x. Our audience is y.", "Our constraint is z.", "Our budget is q."]
    assert sk(t) == {"context": 3}


def test_negation_is_not_a_signal():
    assert sk(["I did not verify any of it, I just pasted it in."]) == {}
    assert sk(["I forgot to verify the numbers."]) == {}
    assert sk(["Please verify the numbers."]) == {"verification": 1}


def test_quote_is_the_matching_sentence():
    (s,) = rule_extract(["Thanks. Return a table with columns owner, risk and date."])
    assert s.quote == "Return a table with columns owner, risk and date."


def test_reproducible():
    t = ["Try again, but start from the customer's problem."]
    assert rule_extract(t) == rule_extract(t)


def test_validate_drops_invented_quotes_and_bad_levels():
    turns = ["Our audience is the finance board, so keep it non-technical."]
    raw = [
        {"skill": "context", "level": 2, "quote": "our audience is the finance board"},
        {"skill": "judgment", "level": 3, "quote": "I am the best at deciding things"},
        {"skill": "nonsense", "level": 1, "quote": "our audience is the finance board"},
        {"skill": "iteration", "level": 9, "quote": "our audience is the finance board"},
        {"skill": "context", "level": 1, "quote": "our audience is the finance board"},
        "not an object",
    ]
    ok, rej = validate(raw, turns)
    assert [(s.skill, s.level) for s in ok] == [("context", 2)]
    assert {r["reason"] for r in rej} == {
        "quote is not in the transcript", "unknown skill", "level outside 1-3",
        "duplicate skill", "not an object",
    }


def test_validate_rejects_non_list():
    assert validate({"skill": "context"}, ["x"]) == ([], [])
