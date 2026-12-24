import pytest

from cases import question, read
from swapdesk.models import Case, Desk, Question, Settings
from swapdesk.review import hours_text, review, telling_words
from swapdesk.sample import sample
from swapdesk.table import BadTable, from_table


def answer_all(q):
    for c in q.cases:
        c.answer = c.sample_answer


def only(q, **settings):
    return review(Desk(questions=[q], settings=Settings(**settings)))["questions"][0]


def test_before_reading_the_sample():
    r = review(sample())
    assert (r["charts"], r["answers"], r["disagreements"]) == (600, 1800, 56)
    assert [q["verdict"] for q in r["questions"]] == [None] * 3
    assert r["routes"] == {"nursing": "current", "home": "current", "therapy": "current"}
    assert r["saves"] == 0


def test_only_a_passed_question_moves_to_the_candidate():
    d = sample()
    for q in d.questions:
        answer_all(q)
    r = review(d)
    assert r["routes"] == {"nursing": "candidate", "home": "current", "therapy": "current"}
    # 200,000 answers a month, $21 against $4 for a thousand.
    assert r["saves"] == 200 * 17


def test_the_numbers_behind_a_verdict_by_hand():
    q = only(read(question(8, 1), 8, 1))
    assert (q["harm_new"], q["harm_old"], q["verdict"]) == (8, 1, "keep")
    assert "8" in q["why"] and "2 in 100" in q["why"]  # 10 / 512 = 1.95%


def test_needless_work_is_a_range_until_all_is_read():
    # Candidate says yes where no is right: 4 of 600 charts, 200,000 a month, 6 minutes: 4/600 x 200,000 x 6 / 60 = 133 h.
    q = question(0, 4)
    assert only(q, limit=0.5)["extra_hours"] == [0, 133]
    assert only(read(q, 0, 0), limit=0.5)["extra_hours"] == [133, 133]


def test_the_open_verdict_says_how_many_charts_it_takes():
    q = only(read(question(5, 1), 5, 1))
    assert q["verdict"] == "open"
    assert q["needed"] > 600
    assert f"{q['needed']:,}" in q["why"]


def test_an_unclear_note_is_named_as_the_obstacle():
    q = question(6, 0)
    for c in q.cases:
        c.answer = "unclear"
    r = only(q)
    assert r["verdict"] is None and r["next"] is None
    assert "6 notes do not say" in r["why"]


def test_the_word_the_misses_share():
    d = sample()
    answer_all(d.questions[0])
    found = telling_words(d.questions[0])
    assert found[0]["word"] == "planned"
    assert found[0]["misses"] > found[0]["of_misses"] / 2 > found[0]["others"]


def test_the_release_note_and_the_test_set():
    d = sample()
    answer_all(d.questions[0])
    r = review(d)
    assert "Safe to go home: stays on the current model." in r["memo"]
    assert "Needs a nurse every day: not decided" in r["memo"]
    assert r["test_set"].count("\n") == 19
    assert '"chart": "H-101", "question": "home", "expected": "no"' in r["test_set"]


# --- the reader's own answers -------------------------------------------------------------

ROWS = "chart,question,harmful,current,candidate,text,answer\n"


def test_agreements_are_counted_and_dropped():
    d = from_table(ROWS + "1,Fall risk,no,yes,yes,,\n2,Fall risk,no,yes,no,Fell twice.,\n3,Fall risk,no,No,YES,\"Walks, steady.\",no\n1,Pain,no,no,no,,\n", Settings())
    fall, pain = d.questions
    assert (fall.charts, len(fall.cases), fall.cases[1].answer, fall.cases[1].text) == (3, 2, "no", "Walks, steady.")
    assert (pain.charts, pain.cases) == (1, [])


@pytest.mark.parametrize("text,says", [
    ("", "empty"),
    ("chart,question\n1,Fall", "no column 'harmful'"),
    (ROWS + "1,Fall,no,perhaps,no,,", "line 2: current must be yes or no"),
    (ROWS + "1,Fall,no,yes,no,,\n1,Fall,no,yes,no,,", "line 3: chart 1 is listed twice"),
    (ROWS + "1,Fall,no,yes,no,,\n2,Fall,yes,yes,no,,", "line 3: the harmful answer"),
    (ROWS + ",Fall,no,yes,no,,", "line 2: chart is empty"),
    (ROWS + "\n".join(f"{i},Fall,no,yes,no,," for i in range(301)), "at most 300"),
])
def test_a_bad_table_says_where(text, says):
    with pytest.raises(BadTable) as e:
        from_table(text, Settings())
    assert says in str(e.value)


def test_a_case_needs_a_disagreement():
    with pytest.raises(ValueError):
        Case(id="1", current="yes", candidate="yes")
    with pytest.raises(ValueError):
        Question(id="q", name="Q", harmful="no", charts=1, cases=[Case(id=str(i), current="yes", candidate="no") for i in range(2)])


def test_no_text_tells_which_model_said_what_before_the_verdict():
    d = sample()
    q = d.questions[0]
    q.cases[0].answer = "no"
    r = review(d)
    assert r["questions"][0]["why"] == "1 of 20 disagreements read. 19 unread charts could still change the verdict."
    assert "alone" not in r["memo"]
    for c in q.cases:
        c.answer = "unclear"
    assert "alone" not in review(d)["memo"]


def test_a_verdict_reached_without_reading_says_so():
    q = only(question(1, 1), limit=50)
    assert (q["verdict"], q["read"]) == ("switch", 0)
    assert q["why"].startswith("No chart needs reading.")


def test_close_to_the_limit_is_not_called_over_it():
    # 5 in 600 is 8.3333 in 1,000: under a limit of 8.34, but no usable number of charts tells them apart.
    q = only(read(question(5, 0, charts=600), 5, 0), limit=8.34, sureness=99)
    assert (q["verdict"], q["needed"]) == ("open", None)
    assert "8.34 or more" not in q["why"]


def test_the_most_the_swap_could_save():
    # Three questions, 200,000 answers a month each, $17 less for a thousand.
    assert review(sample())["could_save"] == 3 * 200 * 17


def test_staff_hours_read_as_one_range():
    assert hours_text(-333, 33) == "between 333 fewer and 33 more staff hours a month"
    assert hours_text(133, 133) == "133 more staff hours a month"
    assert hours_text(0, 0) == "the same staff time"
    assert hours_text(0, 33) == "between 0 and 33 more staff hours a month"
