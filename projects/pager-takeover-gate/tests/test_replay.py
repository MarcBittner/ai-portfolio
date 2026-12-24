import numpy as np
from helpers import dataset, flat, incident, monitor_tf

from pagergate.replay import replay_service
from pagergate.terraform import read

DAY = 1440
NOON = 720


def run(tf, series, incidents, tier=1):
    return replay_service("api", tier, read(tf), dataset(series, incidents))


def first(result):
    return result["incidents"][0]


def test_page_time_is_counted_from_the_start_of_the_incident():
    # Errors start in minute 720. avg of 5 passes 40 when 3 of 5 minutes are 100: minute 722, known at 723.
    s = [("err", {"service": "api"}, flat(DAY, 0, m720_760=100), "gauge")]
    r = run(monitor_tf("avg(last_5m):avg:err{service:api} > 40", 40), s, [incident(NOON, 760, reported=745)])
    assert first(r)["status"] == "paged" and first(r)["minutes"] == 3
    assert first(r)["phone_minutes"] == 25
    assert r["ready"] and r["false_pages"] == 0


def test_a_late_page_is_a_miss_for_a_tier_one_service_and_fine_for_tier_two():
    # avg of 15 passes 90 only when 14 of 15 minutes are 100: minute 733, known at 734.
    s = [("err", {"service": "api"}, flat(DAY, 0, m720_760=100), "gauge")]
    tf = monitor_tf("avg(last_15m):avg:err{service:api} > 90", 90)
    assert first(run(tf, s, [incident(NOON, 760)], tier=1))["status"] == "late"
    assert first(run(tf, s, [incident(NOON, 760)], tier=2))["status"] == "paged"
    assert first(run(tf, s, [incident(NOON, 760)], tier=1))["minutes"] == 14


def test_evaluation_delay_is_added_to_the_page_time():
    s = [("err", {"service": "api"}, flat(DAY, 0, m720_760=100), "gauge")]
    tf = monitor_tf("max(last_1m):avg:err{service:api} > 40", 40, extra="evaluation_delay = 900")
    assert first(run(tf, s, [incident(NOON, 760)]))["minutes"] == 16


def test_average_hides_one_failing_group_and_grouping_finds_it():
    s = [("err", {"service": "api", "site": "a"}, flat(DAY, 0), "gauge"),
         ("err", {"service": "api", "site": "b"}, flat(DAY, 0, m720_760=100), "gauge")]
    inc = [incident(NOON, 760)]
    hidden = run(monitor_tf("avg(last_5m):avg:err{service:api} > 60", 60), s, inc)
    assert first(hidden)["status"] == "missed" and not hidden["ready"]
    assert "50" in first(hidden)["monitors"][0]["why"] and "60" in first(hidden)["monitors"][0]["why"]
    seen = run(monitor_tf("avg(last_5m):avg:err{service:api} by {site} > 60", 60), s, inc)
    assert first(seen)["status"] == "paged" and first(seen)["minutes"] == 4


def test_a_monitor_that_only_writes_to_chat_pages_nobody():
    s = [("err", {"service": "api"}, flat(DAY, 0, m720_760=100), "gauge")]
    tf = monitor_tf("max(last_1m):avg:err{service:api} > 40", 40, message="https://r.example.com @slack-alerts")
    r = run(tf, s, [incident(NOON, 760)])
    assert first(r)["status"] == "missed"
    assert "@slack-alerts" in first(r)["monitors"][0]["why"]
    assert r["pages"] == 0 and not r["ready"]


def test_a_pager_handle_inside_the_warning_block_does_not_page_on_alert():
    s = [("err", {"service": "api"}, flat(DAY, 0, m720_760=100), "gauge")]
    msg = "https://r.example.com {{#is_warning}}@pagerduty-sre{{/is_warning}} @slack-alerts"
    r = run(monitor_tf("max(last_1m):avg:err{service:api} > 40", 40, message=msg), s, [incident(NOON, 760)])
    assert first(r)["status"] == "missed"


def silent():
    return [("lag", {"service": "api"}, flat(DAY, 5, m720_760=np.nan), "gauge")]


def test_a_metric_that_stops_is_silence_unless_no_data_pages():
    q = "avg(last_5m):avg:lag{service:api} > 60"
    quiet = run(monitor_tf(q, 60), silent(), [incident(NOON, 760)])
    assert first(quiet)["status"] == "missed"
    assert "stopped" in first(quiet)["monitors"][0]["why"]
    loud = run(monitor_tf(q, 60, extra="notify_no_data = true\n no_data_timeframe = 10"), silent(),
               [incident(NOON, 760)])
    assert first(loud)["status"] == "paged" and first(loud)["minutes"] == 10


def test_an_alert_that_was_already_open_for_a_day_does_not_count_as_a_page():
    s = [("err", {"service": "api"}, flat(3 * DAY, 100), "gauge")]
    start = 2 * DAY + NOON
    r = run(monitor_tf("max(last_1m):avg:err{service:api} > 40", 40), s, [incident(start, start + 40)])
    assert first(r)["status"] == "missed" and "already" in first(r)["monitors"][0]["why"]


def test_an_early_warning_still_open_at_the_start_counts():
    s = [("disk", {"service": "api"}, flat(DAY, 0, m600_760=95), "gauge")]
    r = run(monitor_tf("max(last_1m):avg:disk{service:api} > 90", 90), s, [incident(NOON, 760)])
    assert first(r)["status"] == "paged" and first(r)["minutes"] == 0 and r["false_pages"] == 0


def test_a_recovery_threshold_keeps_one_alert_instead_of_many():
    wave = flat(DAY, 0)
    wave[700:760] = np.tile([95, 85], 30)
    s = [("cpu", {"service": "api"}, wave, "gauge")]
    tf = monitor_tf("max(last_1m):avg:cpu{service:api} > 90", 90)
    assert run(tf, s, [])["alerts"] == 30
    assert run(tf.replace("critical = 90", "critical = 90\n critical_recovery = 80"), s, [])["alerts"] == 1


def test_pages_within_thirty_minutes_are_one_interruption_and_nights_are_counted_once():
    # 01:00, 01:20 (same interruption), 04:00 (same night), 23:00 (next night), 12:00 (day).
    s = [("x", {"service": "api"}, flat(2 * DAY, 0, m60_65=9, m80_85=9, m240_245=9, m1380_1385=9, m720_725=9),
          "gauge")]
    r = run(monitor_tf("max(last_1m):avg:x{service:api} > 5", 5), s, [])
    assert r["alerts"] == 5 and r["pages"] == 4 and r["false_pages"] == 4
    assert len(r["nights"]) == 2


def test_tier_three_waits_for_the_working_day():
    # Monday 23:00. Nobody is woken: the page is read at 08:00 on Tuesday, 0 working minutes later.
    s = [("x", {"service": "api"}, flat(3 * DAY, 0, m1380_2100=9), "gauge")]
    r = run(monitor_tf("max(last_1m):avg:x{service:api} > 5", 5), s, [incident(1380, 2100)], tier=3)
    assert r["nights"] == [] and first(r)["status"] == "paged"


def ok():
    return [("x", {"service": "api", "resident_id": "R-1"}, flat(DAY, 0), "count")]


def kinds(r):
    return {b["kind"] for b in r["blockers"]}


def test_resident_identifiers_in_a_page_block_the_takeover():
    by = run(monitor_tf("sum(last_5m):sum:x{service:api} by {resident_id}.as_count() > 5", 5), ok(), [])
    assert kinds(by) == {"resident data"}
    text = "Dose missed for {{ resident.name }} https://r.example.com @pagerduty-sre"
    assert "resident data" in kinds(run(monitor_tf("max(last_5m):sum:x{service:api} > 5", 5, message=text), ok(), []))
    chat = "{{log.attributes.patient_dob}} https://r.example.com @slack-x"
    assert "resident data" in kinds(run(monitor_tf("max(last_5m):sum:x{service:api} > 5", 5, message=chat), ok(), []))


def test_no_runbook_or_no_pager_or_an_unreadable_monitor_block_the_takeover():
    q = "max(last_5m):sum:x{service:api} > 5"
    assert kinds(run(monitor_tf(q, 5, message="@pagerduty-sre"), ok(), [])) == {"no runbook"}
    assert "nobody paged" in kinds(run("", ok(), []))
    assert "cannot replay" in kinds(run(monitor_tf("avg(last_5m):anomalies(avg:x{*}) > 1", 1), ok(), []))
    assert "cannot replay" in kinds(run(monitor_tf(q, 7), ok(), []))  # threshold and query disagree


def test_too_many_false_pages_block_the_takeover():
    noisy = flat(7 * DAY, 0)
    noisy[600::DAY] = 9
    r = run(monitor_tf("max(last_1m):avg:x{service:api} > 5", 5), [("x", {"service": "api"}, noisy, "gauge")], [])
    assert kinds(r) == {"noise"}


def test_a_monitor_for_another_service_does_not_count():
    s = [("err", {"service": "web"}, flat(DAY, 0, m720_760=100), "gauge")]
    tf = monitor_tf("max(last_1m):avg:err{service:web} > 40", 40).replace("service:api", "service:web")
    assert "nobody paged" in kinds(run(tf, s, [incident(NOON, 760)]))
