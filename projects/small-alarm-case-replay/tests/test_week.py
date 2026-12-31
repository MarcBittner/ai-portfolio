from alarmcases.attacks import ATTACKS
from alarmcases.engine import gather, peak
from alarmcases.report import TEMPTING, work_week
from alarmcases.rules import LINE, POINTS, RULES
from alarmcases.week import ENTITIES, make_week


def missed(report):
    return [a["key"] for a in report["attacks"] if not a["found"]]


def test_the_week_has_200_people_and_computers_and_seven_days_of_signals():
    signals, truth = make_week()
    assert len(set(ENTITIES)) == 200
    assert {s.day for s in signals} == set(range(1, 8))
    assert 2000 <= len(signals) <= 3000
    assert set(truth) == {a.key for a in ATTACKS}


def test_each_attack_reaches_the_line_on_its_own_signals_without_help_from_noise():
    signals, truth = make_week()
    for attack in ATTACKS:
        own = [s for s in signals if s.id in truth[attack.key]]
        assert peak(own, POINTS) >= LINE, attack.key


def test_the_starting_settings_find_all_five_in_a_far_shorter_list():
    report = work_week()
    assert missed(report) == []
    assert report["cases_total"] < report["alarms_total"] / 20


def test_the_tempting_setting_halves_the_list_and_loses_one_attack():
    start = work_week()
    report = work_week(*TEMPTING)
    assert report["cases_total"] <= start["cases_total"] * 0.55
    assert missed(report) == ["attachment"]
    lost = next(a for a in report["attacks"] if not a["found"])
    assert lost["best_score"] < report["line"]
    assert lost["showing"]["rule"] == RULES["powershell"].name
    assert (lost["showing"]["points_before"], lost["showing"]["points_now"]) == (15, 5)


def test_raising_the_line_can_lose_an_attack_and_names_the_signal():
    report = work_week(line=85)
    assert missed(report)
    assert all(a["showing"]["rule"] for a in report["attacks"] if not a["found"])


def test_putting_the_points_back_finds_it_again():
    work_week(*TEMPTING)
    assert missed(work_week()) == []


def test_another_rule_shortens_the_list_and_keeps_all_five():
    start = work_week()
    report = work_week("wrong_passwords", 5)
    assert report["cases_total"] < start["cases_total"]
    assert missed(report) == []


def test_the_report_counts_what_the_engine_returns():
    signals, _ = make_week()
    report = work_week()
    assert report["cases_total"] == len(gather(signals, POINTS, LINE)) == len(report["cases"])
    assert sum(day["alarms"] for day in report["days"]) == len(signals)
    assert sum(day["cases"] for day in report["days"]) == report["cases_total"]


def test_a_case_shows_points_that_add_up_to_its_score_and_a_due_time():
    for case in work_week()["cases"]:
        assert sum(s["points"] for s in case["signals"] if not s["joined"]) == case["score"]
        assert case["owner"] and case["due"] and case["left"]
