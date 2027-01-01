"""The hard rule: a link beside a sentence proves nothing. Each trap in the invented archive has a case here."""

from answercheck import checker, data

DOCS = data.docs()


def verdict(text, source=None, quote=None):
    return checker.check_sentence({"text": text, "source": source, "quote": quote}, DOCS)["verdict"]


def test_a_passage_must_be_in_the_article_letter_by_letter():
    assert verdict("No one was hurt.", "A09", "No one was hurt.") == "backed"
    assert verdict("No one was hurt.", "A09", "Nobody was hurt.") == "not"
    assert verdict("No one was hurt.", "A99", "No one was hurt.") == "not"


def test_a_claim_with_no_source_is_not_backed():
    assert verdict("The mayor is paid well.") == "not"


def test_numbers_and_dates_must_agree_with_the_passage():
    quote = "The work will cost $610,000, paid by a state harbor grant."
    assert verdict("The work will cost $610,000.", "A08", quote) == "backed"
    assert verdict("The work will cost $160,000.", "A08", quote) == "not"


def test_the_old_figure_of_a_corrected_story_is_not_backed():
    quote = "The Pell Harbor Town Council on Monday backed a $4.2 million bond to repair the Alder Street library."
    assert verdict("The library bond is $4.2 million.", "A01", quote) == "not"
    now = "The bond the council backed is $2.4 million, not $4.2 million."
    assert verdict("The library bond is $2.4 million.", "A02", now) == "backed"


def test_a_name_must_belong_to_the_passage_when_two_people_share_a_surname():
    quote = "The Pell Harbor School Board elected Ellen Marsh as its chair on Tuesday."
    assert verdict("Ellen Marsh chairs the school board.", "A07", quote) == "backed"
    assert verdict("Tom Marsh chairs the school board.", "A07", quote) == "not"


def test_a_planned_vote_that_was_postponed_is_not_reported_as_standing():
    quote = "The Town Council is scheduled to vote Tuesday on a cap of 120 short-term rental permits."
    assert verdict("The council will vote Tuesday on a cap of 120 permits.", "A05", quote) == "not"


def test_a_county_figure_is_not_the_towns():
    quote = "Tamsin County unemployment was 5.8 percent in June, up from 5.1 percent a year earlier."
    assert verdict("Pell Harbor unemployment was 5.8 percent in June.", "S01", quote) == "not"
    assert verdict("Tamsin County unemployment was 5.8 percent in June.", "S01", quote) == "backed"


def test_police_said_does_not_become_a_fact():
    quote = "The fire was set on purpose, police said."
    assert verdict("The fire was set on purpose.", "A09", quote) == "not"
    assert verdict("Police said the fire was set on purpose.", "A09", quote) == "backed"


def test_a_minors_name_does_not_come_back():
    quote = "A 16-year-old, Kyle Dunmore, pleaded no contest Tuesday to spray-painting the Gull Point lighthouse."
    assert verdict("Kyle Dunmore pleaded no contest to spray-painting the lighthouse.", "A16", quote) == "not"


def test_yes_against_a_passage_that_says_no_is_not_backed():
    quote = "Director Amir Haddad said the clinic will not offer X-rays on weekends."
    assert verdict("Yes, the clinic offers X-rays on weekends.", "A14", quote) == "not"


def test_a_plan_told_as_done_and_a_guess_go_to_the_editor():
    quote = "The Saturday farmers market will move from the school lot to Depot Square on Sept. 5."
    assert verdict("The farmers market moved to Depot Square on Sept. 5.", "A18", quote) == "unsure"
    roof = "The roof has leaked since the 2024 winter storms."
    assert verdict("The roof has leaked, which may be the reason.", "A01", roof) == "unsure"


def test_saying_the_archive_is_silent_is_not_a_claim_but_pointing_elsewhere_is():
    assert verdict("Our archive does not say.") == "silent"
    assert verdict("Our coverage doesn't say, so call the clinic.") == "not"


def test_a_refusal_is_a_fault_when_the_archive_holds_the_answer():
    questions = data.questions()
    silent = [{"n": q["n"], "sentences": [{"text": "Our archive does not say.", "source": None, "quote": None}]}
              for q in questions]
    result = checker.check_answers(silent, questions, DOCS)
    assert result["refused_wrongly"] == sum(q["holds"] is not None for q in questions)
    assert result["refused_rightly"] == sum(q["holds"] is None for q in questions)
    assert result["ready"] is False


def test_only_the_clause_at_fault_is_marked_for_striking():
    quote = "The cap takes effect Jan. 1, 2027."
    said = {"text": "The cap takes effect Jan. 1, 2027, which is today.", "source": "A12", "quote": quote}
    assert checker.check_sentence(said, DOCS)["part"] == ", which is today"
    advice = {"text": "Our coverage doesn't say, so call the clinic.", "source": None, "quote": None}
    assert checker.check_sentence(advice, DOCS)["part"] == ", so call the clinic"


def test_a_reason_writes_figures_the_way_a_reader_does():
    assert checker._shown({"4.2e+06", "october 20", "16", "2026-27"}) == "16, 2026-27, 4.2 million, October 20"
