import pytest

from promisedesk import letter

FACTS = {"language": "en", "customer": "Blue Dome Insurance", "verdict": "late", "asked": "2027-03-12", "date": "2027-03-24",
         "later": [{"name": "Uzbek voice", "nameRu": "голос на узбекском", "date": "2027-05-20"}],
         "needs": [{"kind": "language", "name": "Uzbek chat", "nameRu": "чат на узбекском"}], "others": ["Steppe Retail Bank", "Tulip Mobile"]}
GOOD = ("Dear Blue Dome Insurance team,\nYou asked to go live on 12 March 2027. The date we can stand behind is 24 March 2027. "
        "Uzbek voice follows by 20 May 2027. Please tell us if that works.")


def test_template_states_the_date_and_passes_its_own_check():
    for lang in ("en", "ru"):
        for verdict in ("late", "tight", "safe", "blocked"):
            f = FACTS | {"language": lang, "verdict": verdict, "date": None if verdict == "blocked" else FACTS["date"],
                         "later": [] if verdict == "blocked" else FACTS["later"]}
            assert letter.problem(letter.template(f), f) == "", (lang, verdict)
    assert "24 марта 2027" in letter.template(FACTS | {"language": "ru"})


def test_no_date_is_offered_when_there_is_none():
    text = letter.template(FACTS | {"verdict": "blocked", "date": None, "later": []})
    assert "cannot give you a launch date" in text and "24 March" not in text


@pytest.mark.parametrize("change,why", [
    (("24 March 2027", "late March"), "left out"),
    (("20 May 2027", "1 May 2027"), "date for Uzbek voice"),
    (("Please tell", "Work starts on 1 March 2027. Please tell"), "invented"),
    (("Please tell", "We guarantee it. Please tell"), "guarantee"),
    (("Please tell", "Steppe Retail Bank comes first. Please tell"), "another customer"),
    (("Please tell", "Another customer had an incident. Please tell"), "another customer"),
    (("Please tell", "We offer a $5,000 discount. Please tell"), "money"),
    (("Uzbek voice follows by 20 May 2027. ", ""), "Uzbek voice"),
    (("Please tell", "Work ends in 3 weeks. Please tell"), "invented"),
])
def test_a_bad_draft_is_refused_with_the_reason(change, why):
    out = letter.write(FACTS, chat=lambda s, p: (GOOD.replace(*change), "test model"))
    assert out["source"] == "rules" and why in out["note"]
    assert "24 March 2027" in out["text"]


def test_a_good_draft_is_used():
    assert letter.write(FACTS, chat=lambda s, p: (GOOD, "test model"))["source"] == "model"


def test_a_russian_letter_must_be_russian():
    assert letter.write(FACTS | {"language": "ru"}, chat=lambda s, p: (GOOD, "m"))["source"] == "rules"
