"""Cases worked out by hand on tiny inputs; the arithmetic is in the comments."""

import pytest

from patterndesk.decide import advise_part, chance, evaluate, replay, verdict, weeks_to_move
from patterndesk.lookup import is_right, look_up
from patterndesk.tables import PARTS, Change, Document, Question, load

DOCS = [
    Document("T", "A", "Leave policy", "current", "all", "Notice is 90 days. // Parental leave is 20 weeks."),
    Document("T", "B", "Leave policy 2023", "replaced", "all", "Notice in 2023 was 30 days."),
    Document("T", "C", "Salary bands", "current", "hr", "Band four starts at 60000."),
]
BASE = {"rights": "on", "versions": "current", "passage": "paragraph", "words": "none", "floor": "35"}


def ask(question, reader="staff", words=None, **over):
    return look_up(DOCS, question, reader, BASE | over, words or {})


def test_reading_rights_hide_the_page_only_when_on():
    assert ask("band four salary").doc is None
    assert ask("band four salary", rights="off").doc == "C"
    assert ask("band four salary", reader="hr").doc == "C"


def test_a_replaced_page_is_only_found_when_versions_are_all():
    assert ask("notice 2023").doc != "B"
    assert ask("notice 2023", versions="all").doc == "B"


def test_match_floor_is_the_weighted_share_of_question_words():
    # Four passages. "band" is in one, "xylophone" in none: weights ln(1+3.5/1.5)=1.204, ln(1+4.5/0.5)=2.303.
    # Share = 1.204 / 3.507 = 34.3 percent.
    hit = ask("band xylophone", reader="hr", floor="20")
    assert hit.doc == "C" and round(hit.match, 1) == 34.3
    assert ask("band xylophone", reader="hr", floor="35").doc is None


def test_word_list_reaches_the_page_the_plain_words_miss():
    assert ask("maternity").doc is None
    assert ask("maternity", words={"maternity": ["parental"]}).doc == "A"


@pytest.mark.parametrize(
    ("fixed", "broken", "p"),
    [(4, 0, 1 / 16), (3, 0, 1 / 8), (5, 1, 7 / 64), (6, 1, 8 / 128), (0, 0, 1.0), (1, 3, 15 / 16)],
)
def test_chance_that_luck_alone_does_this(fixed, broken, p):
    assert chance(fixed, broken) == pytest.approx(p)


@pytest.mark.parametrize(
    ("args", "want"),
    [
        # better, worse, must-pass still failing, must-pass repaired, questions
        ((9, 0, 1, 0, 12), "stop"),  # nine better answers do not buy one must-pass failure
        ((9, 0, 1, 1, 12), "stop"),
        ((1, 0, 0, 1, 12), "first"),
        ((1, 2, 0, 1, 12), "worse"),
        ((4, 0, 0, 0, 6), "few"),
        ((1, 2, 0, 0, 12), "worse"),
        ((4, 0, 0, 0, 12), "clear"),
        ((3, 0, 0, 0, 12), "unclear"),
        ((1, 1, 0, 0, 12), "unclear"),
        ((0, 0, 0, 0, 12), "same"),
    ],
)
def test_team_verdict(args, want):
    assert verdict(*args) == want


def test_replay_fixes_a_shared_fault_once_and_queues_the_rest():
    changes = [
        Change(1, "A", "rights", "Leak", 7),
        Change(2, "B", "rights", "leak ", 8),
        Change(1, "A", "words", "one", 2),
        Change(1, "B", "words", "two", 2),
        Change(2, "B", "words", "three", 2),
    ]
    # Rights shared: one request of 4 h, done in week 1. Words stay with the teams: 2+2+2 = 6 h. Today: 21 h.
    r = replay(changes, {"rights"}, owner_hours=4, request_hours=4)
    assert (r.owner_hours, r.team_hours, r.today_hours, r.longest_wait, r.overloaded) == (4, 6, 21, 0, False)
    # Both shared: 4 requests of 4 h at 4 h a week. Three arrive in week 1 and finish in 1, 2, 3; the fourth
    # arrives in week 2 and finishes in week 4: it waits 2 weeks.
    r = replay(changes, {"rights", "words"}, owner_hours=4, request_hours=4)
    assert (r.owner_hours, r.team_hours, r.longest_wait, r.overloaded) == (16, 0, 2, True)


def test_replay_reports_requests_left_open():
    changes = [Change(12, "A", "floor", f"f{i}", 1) for i in range(3)]
    r = replay(changes, {"floor"}, owner_hours=4, request_hours=4)
    assert r.unfinished == 2 and r.overloaded


def test_replay_with_an_owner_who_has_no_hours():
    r = replay([Change(1, "A", "floor", "f", 1)], {"floor"}, owner_hours=0, request_hours=4)
    assert r.unfinished == 1 and r.overloaded


def test_move_that_does_not_fit_names_the_smallest_undated_item_that_closes_the_gap():
    items = [("Launch", 20, True), ("Tuning", 6, False), ("Experiment", 4, False)]
    # 32 - 30 = 2 h free. 16 h in two weeks is 8 h a week, so 6 h are missing: only "Tuning" covers that.
    assert weeks_to_move(32, items, 16) == {"free": 2, "weeks": 8, "gap": 6, "pause": "Tuning", "covers": True}
    # 12 h needs 6 h a week: 4 missing, the experiment is enough.
    assert weeks_to_move(32, items, 12)["pause"] == "Experiment"
    # 4 h fits.
    assert weeks_to_move(32, items, 4) == {"free": 2, "weeks": 2, "gap": 0, "pause": None, "covers": True}
    assert weeks_to_move(20, items[:1], 6) == {"free": 0, "weeks": None, "gap": 3, "pause": None, "covers": False}


PLAN = {p: {"mode": "team"} for p in PARTS} | {"changes": {}}


def two_teams(second_question):
    head = {
        "teams": "team,rights,versions,passage,words,floor,move_hours,week_hours\n"
        "A,on,current,paragraph,none,35,4,32\nB,on,all,paragraph,none,35,4,32\n",
        "documents": "team,id,title,status,readers,text\n"
        "A,A1,Notice,current,all,Notice is 90 days.\nA,A2,Notice 2023,replaced,all,Notice in 2023 was 30 days.\n"
        "B,B1,Notice,current,all,Notice is 60 days.\nB,B2,Notice 2023,replaced,all,Notice in 2023 was 14 days.\n",
        "questions": "team,question,reader,expect,answer_contains,must_pass\n"
        "A,notice,staff,A1,90 days,yes\n" + second_question,
        "words": "team,word,means\n",
        "changes": "week,team,part,fault,hours\n1,A,versions,Old page,3\n2,B,versions,Old page,3\n",
        "work": "team,item,hours,customer_date\n",
    }
    return load(head)


def test_a_part_is_shared_only_when_one_value_works_for_all_teams():
    # B asks for the old page: "current" loses it for B, and "all" loses nothing.
    clash = advise_part(two_teams("B,notice in 2023,staff,B2,14 days,yes\n"), PLAN, "versions")
    assert [o["value"] for o in clash["options"] if o["broken"]] == ["current"]
    # B asks for the current page only: "current" breaks nothing and the fault was fixed twice.
    fine = advise_part(two_teams("B,notice,staff,B1,60 days,yes\n"), PLAN, "versions")
    assert (fine["mode"], fine["value"]) == ("same", "current")


def test_an_average_gain_never_outweighs_a_must_pass_failure():
    data = two_teams("B,notice in 2023,staff,B2,14 days,yes\n")
    assert evaluate(data, PLAN, 6, 4)["headline"]["code"] == "nothing"
    out = evaluate(data, PLAN | {"versions": {"mode": "same", "value": "current"}}, 6, 4)
    assert out["headline"]["code"] == "stop"
    b = next(t for t in out["teams"] if t["team"] == "B")
    assert (b["verdict"], b["broken"], b["mustFailing"]) == ("stop", 1, 1)


def test_a_change_in_the_teams_own_setting_counts_against_what_it_runs_today():
    # A runs "current" today. Asking A to use "all" keeps 90 days on top, so nothing breaks; asking B to use
    # "current" loses its 2023 question.
    data = two_teams("B,notice in 2023,staff,B2,14 days,yes\n")
    out = evaluate(data, PLAN | {"changes": {"B": {"versions": "current"}}}, 6, 4)
    assert {t["team"]: t["broken"] for t in out["teams"]} == {"A": 0, "B": 1}
    question = out["teams"][1]["questions"][0]
    assert question["cause"] == ["versions"]
    # The way back is offered as the one setting that repairs it.
    assert out["teams"][1]["tip"] == {
        "part": "versions", "from": "current", "to": "all", "fixed": 1, "must": 1, "question": "notice in 2023"}


def test_a_page_the_reader_may_not_open_is_never_a_right_answer():
    q = Question(1, "T", "band four salary", "staff", "C", "60000", False)
    assert ask(q.text, rights="off").doc == "C"
    assert not is_right(ask(q.text, rights="off"), q)
    assert is_right(ask(q.text, reader="hr"), q)


def test_a_must_pass_question_that_fails_today_is_not_blamed_on_the_plan():
    # B keeps only current pages today, so its 2023 question is wrong already. Sharing the floor changes nothing there.
    data = two_teams("B,notice in 2023,staff,B2,14 days,yes\n")
    data.teams["B"].settings["versions"] = "current"
    b = evaluate(data, PLAN | {"floor": {"mode": "same", "value": "35"}}, 6, 4)["teams"][1]
    assert (b["verdict"], b["mustFailing"], b["mustBroken"], b["broken"]) == ("stop", 1, 0, 0)
    shared = {"versions": {"mode": "same", "value": "current"}}
    b = evaluate(two_teams("B,notice in 2023,staff,B2,14 days,yes\n"), PLAN | shared, 6, 4)["teams"][1]
    assert (b["mustFailing"], b["mustBroken"]) == (1, 1)
