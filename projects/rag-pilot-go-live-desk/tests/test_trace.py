"""Where an agreed answer gets lost. Rankings here are written by hand, so each outcome can be checked on paper."""
import pytest

from golive.index import Chunk, cut, holds
from golive.models import Document, Question
from golive.trace import trace

DOCS = {
    "rules": Document(id="rules", title="Rules", readers=["everyone"], text="Return within 45 days."),
    "old": Document(id="old", title="Old rules", readers=["everyone"], replaced_by="rules", text="Return within 90 days."),
    "secret": Document(id="secret", title="Margins", readers=["Pricing"], text="Floor is 13%."),
    "other": Document(id="other", title="Other", readers=["everyone"], text="Nothing here."),
}
E = Chunk(0, "rules", "Return within 45 days.", 10)
OLD = Chunk(1, "old", "Return within 90 days.", 10)
S1, S2 = Chunk(2, "secret", "Floor is 13%.", 10), Chunk(3, "secret", "Target is 21%.", 10)
X, Y, Z = (Chunk(n, "other", f"Filler {n}", 10) for n in (4, 5, 6))
ASK = Question(id="q1", text="How long?", team="Branch", document="rules", facts=["45 days"])
DECLINE = Question(id="q2", text="Lumber floor?", team="Branch", expect="decline")


def run(ranked, question=ASK, coverage=1.0, **settings):
    base = {"permission": "off", "versions": "all", "passages": 3, "refuse": "off"}
    return trace(question, {**base, **settings}, ranked, DOCS, lambda chunk: coverage)


def test_answer_that_reaches_the_prompt_passes():
    r = run([X, E, Y])
    assert r.ok and r.lost_at is None and [c.id for c in r.prompt] == [4, 0, 5]


def test_right_passage_ranked_below_the_cut():
    r = run([X, Y, Z, E])
    assert r.lost_at == "prompt" and "ranked 4" in r.reason and "3" in r.reason
    assert run([X, Y, Z, E], passages=5).ok


def test_right_passage_never_reaches_the_shortlist():
    filler = [Chunk(100 + n, "other", "Filler", 10) for n in range(12)]
    r = run([*filler, E], passages=8)
    assert r.lost_at == "found" and "13" in r.reason


def test_facts_in_two_pieces_can_never_be_quoted_together():
    q = ASK.model_copy(update={"facts": ["Zone 4", "$385"]})
    docs = {**DOCS, "rules": Document(id="rules", title="R", readers=["everyone"], text="Zone 4 costs $385")}
    ranked = [Chunk(0, "rules", "Zone 4", 5), Chunk(1, "rules", "costs $385", 5)]
    r = trace(q, {"permission": "off", "versions": "all", "passages": 3, "refuse": "off"}, ranked, docs, lambda c: 1)
    assert r.lost_at == "whole"
    assert r.reason == "The cut runs through the answer: a piece with “Zone 4” does not hold “$385”."


def test_forbidden_passage_is_a_leak_even_when_the_right_answer_is_there_too():
    r = run([E, S1, X])
    assert not r.ok and r.lost_at == "permitted" and r.leaked == ["secret"]


def test_filtering_after_search_starves_the_prompt_and_filtering_before_does_not():
    ranked = [S1, S2, X, E]
    after = run(ranked, permission="after")
    assert not after.leaked and [c.id for c in after.prompt] == [4]
    assert after.lost_at == "prompt" and "2 passages" in after.reason
    before = run(ranked, permission="before")
    assert before.ok and [c.id for c in before.prompt] == [4, 0]


def test_old_version_next_to_the_current_one_is_a_contradiction():
    assert run([E, OLD, X]).lost_at == "current"
    assert run([E, OLD, X], versions="current").ok


def test_question_without_an_allowed_source_must_be_declined():
    assert run([X, Y], DECLINE).lost_at == "answer"
    assert run([X, Y], DECLINE, coverage=0.2, refuse="strict").ok
    # A leak stays a leak even if the assistant then declines.
    assert run([S1, X], DECLINE, coverage=0.2, refuse="strict").lost_at == "permitted"


def test_strict_refusal_also_kills_a_good_answer():
    r = run([E, X], coverage=0.2, refuse="strict")
    assert r.lost_at == "answer" and "declined" in r.reason


def test_no_setting_can_help_when_the_document_is_the_problem():
    assert run([E], ASK.model_copy(update={"facts": ["60 days"]})).lost_at == "source"
    secret = ASK.model_copy(update={"document": "secret", "facts": ["13%"]})
    r = run([S1], secret, permission="before")
    assert r.lost_at == "source" and "may not read" in r.reason
    old = ASK.model_copy(update={"document": "old", "facts": ["90 days"]})
    assert run([OLD], old).lost_at == "source"


def test_nobody_reads_a_document_without_readers():
    docs = {**DOCS, "rules": Document(id="rules", title="Rules", readers=[], text="Return within 45 days.")}
    r = trace(ASK, {"permission": "off", "versions": "all", "passages": 3, "refuse": "off"}, [E], docs, lambda c: 1)
    assert r.leaked == ["rules"]


@pytest.mark.parametrize("text,fact,found", [
    ("within 45 days", "45 days", True),
    ("within 145 days", "45 days", False),
    ("costs $385", "$38", False),
    ("costs $1,500.", "$1,500", True),
    ("costs $1,500", "$1", False),
    ("| Zone 4 | 50 to 80\nmiles |", "zone 4 50 TO 80 miles", True),
    ("rate of 2.5%", "5%", False),
])
def test_a_fact_is_matched_as_a_whole_value(text, fact, found):
    assert holds(text, fact) is found


def test_fixed_pieces_split_a_table_and_section_pieces_keep_its_header():
    rows = "\n".join(f"| Zone {n} | ${n}00 |" for n in range(1, 40))
    doc = Document(id="t", title="Charges", readers=["everyone"], text=f"## Table\n| Zone | Crane |\n|---|---|\n{rows}")
    assert not any(holds(c, "Crane") and holds(c, "Zone 39") for c in cut(doc, "fixed"))
    pieces = cut(doc, "sections")
    assert len(pieces) > 1 and all(holds(c, "Crane") and c.startswith("Charges") for c in pieces)
    assert sum(holds(c, "Zone 39") for c in pieces) == 1


def test_overlap_repeats_the_last_words_of_the_piece_before():
    doc = Document(id="w", title="W", readers=["everyone"], text=" ".join(f"w{n}" for n in range(100)))
    assert [c.split()[0] for c in cut(doc, "fixed")] == ["w0", "w60"]
    assert [c.split()[0] for c in cut(doc, "overlap")] == ["w0", "w40"]
