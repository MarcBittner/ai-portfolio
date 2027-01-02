import random

from alarmcheck import alarm, releases

_ = None  # a minute without data
SERIES = [0, 60, _, 60, _, _, _, _, _, 0]


def states(missing):
    return alarm.states(SERIES, above=50, datapoints=2, periods=3, missing=missing)


# Worked out by hand: 2 of 3 one-minute periods above 50. The first two windows reach back before the series.
def test_not_breaching():
    assert states("notBreaching") == ["OK", "OK", "OK", "ALARM", "OK", "OK", "OK", "OK", "OK", "OK"]


def test_breaching():
    assert states("breaching") == ["ALARM", "ALARM", "ALARM", "ALARM", "ALARM", "ALARM", "ALARM", "ALARM", "ALARM", "ALARM"]


def test_ignore_keeps_the_state():
    assert states("ignore") == ["INSUFFICIENT_DATA", "INSUFFICIENT_DATA", "INSUFFICIENT_DATA", "ALARM", "ALARM", "ALARM", "ALARM", "ALARM", "ALARM", "ALARM"]


def test_missing():
    assert states("missing") == ["OK", "OK", "OK", "ALARM", "OK", "OK", "INSUFFICIENT_DATA", "INSUFFICIENT_DATA", "INSUFFICIENT_DATA", "OK"]


def test_an_alarm_never_goes_off_before_its_minute_is_over():
    result = alarm.run(releases.traffic(releases.HEADLINE), alarm.Alarm("lost", 1, 1))
    first = next(i for i, m in enumerate(releases.traffic(releases.HEADLINE)) if any(u.lost for u in m.new))
    assert result.noticed == first + 1
    assert result.back == result.noticed + 1


def test_videos_lost_between_alarm_and_return_are_counted():
    minutes = releases.traffic(releases.HEADLINE)
    result = alarm.run(minutes, alarm.Alarm("lost", 20, 2))
    assert len(result.lost) == sum(u.lost for m in minutes[: result.back] for u in m.new)
    assert len(result.lost) > sum(u.lost for m in minutes[: result.noticed] for u in m.new)


def test_the_server_error_alarm_misses_the_silent_release_and_stops_the_loud_one():
    server = alarm.Alarm("server", 5, 3)
    assert alarm.run(releases.traffic(releases.HEADLINE), server).noticed is None
    loud = [s for s in releases.saved_releases() if s["version"] == "code-error"]
    assert loud and all(alarm.run(releases.traffic(s), server).noticed for s in loud)


def test_a_too_sharp_alarm_stops_good_releases():
    assert alarm.score(alarm.Alarm("lost", 1, 1))["good_stopped"] > alarm.score(alarm.Alarm("lost", 30, 3))["good_stopped"]


def test_a_counter_inside_the_upload_code_misses_post_max_size():
    uploads = [u for m in releases.traffic({**releases.HEADLINE, "version": "small-post"}) for u in m.new]
    # The naive counter runs where the code sees a file: nothing arrives, so nothing is counted as tried.
    naive = [u for u in uploads if u.answer["script_ran"] and not u.answer["files_empty"]]
    assert sum(u.lost for u in naive) == 0
    assert sum(u.lost for u in uploads) > 50


def test_all_visitors_together_hide_what_one_version_shows():
    minutes = releases.traffic(releases.HEADLINE)
    new = alarm.percent_lost(minutes, both_versions=False)
    both = alarm.percent_lost(minutes, both_versions=True)
    assert new > 60
    assert both < 12


def test_same_input_same_answer():
    a = alarm.Alarm("lost", 10, 2)
    assert alarm.run(releases.traffic(releases.HEADLINE), a) == alarm.run(releases.traffic(releases.HEADLINE), a)


def test_picture_list_and_count_agree_for_200_random_alarms():
    rng = random.Random(7)
    minutes = releases.traffic(releases.HEADLINE)
    truth = [(i, u.athlete) for i, m in enumerate(minutes) for u in m.new if u.lost]
    for _n in range(200):
        a = alarm.Alarm(rng.choice(["server", "lost"]), rng.randint(1, 50), rng.randint(1, 5))
        report = alarm.report(a)
        end = report["back"] or releases.MINUTES
        assert [(r["minute"], r["athlete"]) for r in report["ask_again"]] == [t for t in truth if t[0] < end]
        assert report["lost"] == len(report["ask_again"])
        assert sum(m["tried"] - m["saved"] for m in report["picture"]) == report["lost"]
        assert str(report["lost"]) in report["sentence"]


def test_no_setting_is_right_about_all_sixty():
    """The page says so; this keeps it true."""
    for watch in ("server", "lost"):
        for above in range(1, 51):
            for datapoints in range(1, 6):
                got = alarm.score(alarm.Alarm(watch, above, datapoints))
                assert got["bad_stopped"] < 30 or got["good_stopped"] > 0
