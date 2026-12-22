from datetime import date

from memgraph.extract import effective_date, extract, verify_proposal

DAY = date(2026, 11, 20)


def triples(body):
    return [(t.subject, t.relation, t.object) for t in extract(body, DAY)[0]]


def test_kinship_becomes_an_alias_and_an_edge():
    found, aliases = extract("My sister Anna lives in Boston.", DAY)
    assert [(a.alias, a.name) for a in aliases] == [("my sister", "Anna")]
    assert [(t.subject, t.relation, t.object) for t in found] == [("Anna", "sibling_of", "You"),
                                                                  ("Anna", "lives_in", "Boston")]


def test_project_facts_and_ends():
    assert triples("The Q4 roadmap is blocked. Lee rolled off the Android beta.") == [
        ("Q4 roadmap", "has_status", "blocked"), ("Lee", "works_on", "Android beta")]
    assert extract("Lee rolled off the Android beta.", DAY)[0][0].ends


def test_date_in_the_sentence_beats_the_note_date():
    assert effective_date("Priya took over on October 1.", DAY) == date(2026, 10, 1)
    assert effective_date("The launch moved since December 3.", DAY) == date(2025, 12, 3)
    assert effective_date("Nothing dated.", DAY) == DAY
    assert effective_date("Broken since February 30.", DAY) == DAY


def test_model_proposals_must_be_in_the_note_and_in_the_schema():
    body = "Anna settled in Seattle."
    ok, reason = verify_proposal({"subject": "Anna", "relation": "lives_in", "object": "Seattle"}, body, DAY)
    assert reason == "ok" and ok.object == "Seattle"
    assert verify_proposal({"subject": "Anna", "relation": "lives_in", "object": "Portland"}, body, DAY)[0] is None
    assert verify_proposal({"subject": "Anna", "relation": "adores", "object": "Seattle"}, body, DAY)[0] is None
    assert verify_proposal("nonsense", body, DAY)[0] is None
