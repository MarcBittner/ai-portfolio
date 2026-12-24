"""The hard rule: a verdict comes from where the answer ends, not from its words."""
import csv
from pathlib import Path

import pytest

from answer_replay.answers import parse, write
from answer_replay.judge import draft, judge, repair, words_only
from answer_replay.library import sample_answers, sample_map
from answer_replay.replay import replay

EXPECTED = list(csv.DictReader((Path(__file__).parent / "expected.csv").open()))
ANSWERS = {a.id: a for a in sample_answers()}


@pytest.mark.parametrize("build", ["8.4.0", "8.4.1"])
def test_every_verdict_matches_the_list_written_by_hand(build):
    m = sample_map(build)
    got = {}
    for a in ANSWERS.values():
        j = judge(a, m)
        got[a.id] = j.verdict + (":" + ",".join(j.depends_on) if j.depends_on else "")
    assert got == {row["answer"]: row[build] for row in EXPECTED}


def test_every_answer_works_on_the_build_it_was_verified_on():
    m = sample_map("8.3.0")
    assert {judge(a, m).verdict for a in ANSWERS.values()} == {"works"}


def test_lost_phone_passes_the_words_and_fails_the_replay():
    m, a = sample_map("8.4.0"), ANSWERS["A-15"]
    assert words_only(a, m) == []
    run = replay(a, m, {"plan": "monthly", "sim": "eSIM"}, pictures=True)
    assert (run.outcome, run.got) == ("elsewhere", "no")
    assert run.changed_outside == ["mobile_data = paused"]
    assert run.frames[-1].notice == "Mobile data paused"


def test_two_wrong_answers_match_word_for_word():
    m = sample_map("8.4.0")
    wrong = [a.id for a in ANSWERS.values() if judge(a, m).verdict == "wrong-result"]
    assert wrong == ["A-09", "A-15"]
    assert all(words_only(ANSWERS[i], m) == [] for i in wrong)


def test_lost_phone_is_repaired_through_security():
    r = repair(ANSWERS["A-15"], sample_map("8.4.0"))
    assert r.status == "walked" and r.controls == ["Account", "Security", "Suspend service"]
    assert {x.outcome for x in r.runs} == {"reached"}


def test_wifi_calling_repair_refuses_the_shorter_route_that_wipes_networks():
    r = repair(ANSWERS["A-07"], sample_map("8.4.0"))
    assert r.controls == ["Settings", "Network", "Calling over Wi-Fi"]
    assert r.refused.controls == ["Settings", "Reset network settings"]
    assert r.refused.would_change == ["saved_networks = wiped"]
    assert all(not x.changed_outside for x in r.runs)


def test_a_search_stopped_by_its_limit_is_not_checked():
    m = sample_map("8.4.0")
    assert judge(ANSWERS["A-21"], m).verdict == "not-possible"
    assert judge(ANSWERS["A-21"], m, limit=3).verdict == "not-checked"
    assert draft(ANSWERS["A-21"], m, limit=3).status == "not_checked"


def test_a_goal_that_is_true_from_the_start_proves_nothing():
    a = ANSWERS["A-21"].model_copy(deep=True)
    a.goal.value = "email"
    assert judge(a, sample_map("8.3.0")).verdict == "not-checked"


def test_reaching_the_goal_with_a_side_effect_is_still_wrong():
    a = parse(write(ANSWERS["A-07"]).replace("Tap **Network**.", "Tap **Reset network settings**.")
              .replace("\n3. Turn on **Wi-Fi calling**.", ""))
    run = judge(a, sample_map("8.4.0")).runs[0]
    assert run.got == "on" and run.verdict == "wrong-result" and run.changed_outside == ["saved_networks = wiped"]
