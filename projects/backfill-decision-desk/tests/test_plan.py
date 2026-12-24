from datetime import date, datetime

import pytest

from backfill.plan import Inputs, PlanError, assess, make_plan
from backfill.project import load_project, sample_manifest
from backfill.schedule import Job, run_minutes, schedule

BASE = {"source": "landing.wear_sessions", "column": "worn_hours", "date_column": "upload_date",
            "bad_from": "2026-10-30", "bad_to": "2026-11-11", "today": "2026-11-16", "start": "2026-11-16T20:00",
            "keep_days": 21, "credit_cap": 60}


def plan(manifest=None, **changes):
    return make_plan(load_project(manifest or sample_manifest()), Inputs(**{**BASE, **changes}))


def steps(p):
    return {s["model"]: s for s in p["steps"]}


def days(s):
    return s["day_from"], s["day_to"], s["days"]


# A nightly load at 19:00 does not meet a repair that starts at 20:00 and ends the next afternoon.
QUIET = {"night_from": "19:00", "night_to": "19:30"}


def test_each_model_gets_its_own_days():
    found = assess(load_project(sample_manifest()), Inputs(**BASE), date(2026, 11, 15), date(2026, 11, 16))
    s = {x.model.name: {"day_from": str(x.span[0]), "day_to": str(x.span[1]), "days": x.days} for x in found.steps.values()}
    thirteen = ("2026-10-30", "2026-11-11", 13)
    for name in ("fct_wear_sessions", "clinic_wear_daily", "billable_sessions", "short_wear_calls", "payer_claim_file"):
        assert days(s[name]) == thirteen, name
    # 27 days past 11 Nov is 8 Dec, so every day loaded since 30 Oct: 2 + 15 = 17
    assert days(s["clinic_wear_28d"]) == days(s["assistant_clinic_facts"]) == ("2026-10-30", "2026-11-15", 17)
    # two whole months, November as far as it is loaded: 31 + 15 = 46
    assert days(s["clinic_scorecard_monthly"]) == ("2026-10-01", "2026-11-01", 46)


def test_a_day_loaded_while_the_repair_runs_is_repaired_too():
    # The load that ends 17 Nov 03:30 adds 16 Nov, summed from tables that are not repaired yet.
    p = plan()
    assert p["advice"]["end"] > "2026-11-17T03:30"
    assert days(steps(p)["clinic_wear_28d"]) == ("2026-10-30", "2026-11-16", 18)
    assert days(steps(p)["fct_wear_sessions"])[2] == 13
    assert any("16 Nov" in r for r in p["reasons"])


def test_models_that_do_not_read_the_column_are_left_alone():
    p = plan()
    assert {m["model"] for m in p["untouched"]} == {"firmware_rollout_daily", "order_to_upload_days"}
    assert steps(p).keys() == {
        "fct_wear_sessions", "clinic_wear_daily", "clinic_wear_28d", "clinic_scorecard_monthly", "billable_sessions",
        "short_wear_calls", "payer_claim_file", "assistant_clinic_facts"}


def test_a_sent_file_is_corrected_and_never_overwritten():
    s = steps(plan())["payer_claim_file"]
    assert s["action"] == "correct"
    assert all("payer_claim_file__correction_20261116" in q for q in s["sql"])


def test_days_are_removed_before_they_are_written_again():
    s = steps(plan())["short_wear_calls"]
    assert s["action"] == "replace_days"
    kinds = [q.split()[0].lower() for q in s["sql"]]
    assert kinds == ["begin", "delete", "insert", "commit"]


def test_waiting_until_saturday_loses_a_day_and_the_loss_spreads():
    p = plan(start="2026-11-21T20:00", credit_cap=100, **QUIET)
    # landing keeps 21 days: on 21 Nov the oldest is 31 Oct
    assert p["landing"]["oldest_kept"] == "2026-10-31"
    s = steps(p)
    assert days(s["fct_wear_sessions"])[:2] == ("2026-10-31", "2026-11-11")
    assert s["fct_wear_sessions"]["still_wrong"] == ["2026-10-30", "2026-10-30"]
    assert s["clinic_wear_28d"]["still_wrong"] == ["2026-10-30", "2026-11-20"]
    assert s["clinic_scorecard_monthly"]["still_wrong"] == ["2026-10-01", "2026-10-01"]
    assert {x["name"] for x in p["products"] if x["status"] == "incomplete"} >= {"revenue_pack", "clinic_scorecard"}


def test_nothing_left_in_landing_means_no_repair():
    p = plan(keep_days=2)
    s = steps(p)["fct_wear_sessions"]
    assert s["action"] == "by_hand" and s["minutes"] == 0
    assert "resend" in p["headline"].lower()


def test_a_table_on_another_date_is_replaced_whole():
    # A payer fault is dated by order, billable_sessions by upload: no way to name the days.
    p = plan(source="landing.orders", column="payer", date_column="order_date", keep_days=None)
    s = steps(p)
    assert s["billable_sessions"]["action"] == "replace_all"
    assert "fct_wear_sessions" not in s and "short_wear_calls" not in s


def test_unreadable_sql_is_treated_as_fully_bad_and_said_so():
    m = sample_manifest()
    node = m["nodes"]["model.monitor_platform.clinic_wear_28d"]
    node["compiled_code"] = "select payload:x::int as avg_worn_days_28d, upload_date from " + '"analytics"."core"."clinic_wear_daily"'
    s = steps(plan(m))["clinic_wear_28d"]
    assert s["action"] == "replace_all" and any("could not be read" in n for n in s["why"])


def test_sql_compiled_with_its_incremental_filter_is_not_rerun():
    m = sample_manifest()
    node = m["nodes"]["model.monitor_platform.clinic_wear_daily"]
    node["compiled_code"] = node["compiled_code"].replace(
        "group by", 'where upload_date > (select max(upload_date) from "analytics"."core"."clinic_wear_daily") group by')
    s = steps(plan(m))["clinic_wear_daily"]
    assert s["action"] == "by_hand" and any("--full-refresh" in w for w in s["why"])


def test_a_snapshot_is_left_to_a_person():
    m = sample_manifest()
    m["nodes"]["model.monitor_platform.clinic_wear_28d"]["resource_type"] = "snapshot"
    p = plan(m)
    assert steps(p)["clinic_wear_28d"]["action"] == "by_hand"
    assert steps(p)["assistant_clinic_facts"]["still_wrong"]


def test_a_bad_merge_key_loses_rows_so_counts_are_wrong_too():
    # firmware_rollout_daily only counts rows, but the merge folded several patients into one.
    s = steps(plan(column="session_id"))
    assert "firmware_rollout_daily" in s and any("key" in w for w in s["fct_wear_sessions"]["why"])


def test_nothing_is_rerun_below_a_table_that_cannot_be_fixed():
    p = plan(column="upload_date")  # with a wrong date nobody can say which days hold the bad rows
    assert {x["action"] for x in p["steps"]} == {"by_hand"}
    assert p["advice"]["credits"] == 0 and "cannot" in p["headline"]
    assert not any("size" in r for r in p["reasons"])  # nothing runs, so no size is advised


def test_the_advice_changes_when_the_cap_changes_and_says_why():
    rich, poor = plan(credit_cap=60), plan(credit_cap=50)
    assert rich["advice"]["size"] != poor["advice"]["size"]
    late = lambda p: {x["name"] for x in p["products"] if x["status"] == "late"}
    assert "revenue_pack" not in late(rich) and "revenue_pack" in late(poor)
    assert any("50 credits" in r for r in poor["reasons"])
    assert poor["advice"]["credits"] <= 50


def test_when_something_is_late_anyway_the_money_buys_the_shortest_delay():
    p = plan(credit_cap=50)
    assert p["advice"]["size"] == "S"  # X-Small is cheaper and a day later


def test_a_split_job_is_written_as_separate_transactions():
    p = plan(credit_cap=50)
    s = steps(p)["fct_wear_sessions"]
    # Small: 6 + 13 x 27 = 357 minutes, 300 before the load. 6 + 10 x 27 = 276 fit, then 3 days after 03:30.
    assert s["parts"] == [
        {"from": "2026-10-30", "to": "2026-11-08", "start": "2026-11-16T20:00", "end": "2026-11-17T00:36"},
        {"from": "2026-11-09", "to": "2026-11-11", "start": "2026-11-17T03:30", "end": "2026-11-17T04:57"}]
    assert [q.split()[0] for q in s["sql"]] == ["begin", "delete", "insert", "commit"] * 2


def test_landing_is_judged_on_the_day_it_is_read():
    # On 20 Nov landing keeps 30 Oct. X-Small still reads it on 21 Nov, when 30 Oct is gone. Medium is done before midnight.
    assert plan(start="2026-11-20T20:00", credit_cap=100)["landing"]["lost_days"] == 0
    assert plan(start="2026-11-20T20:00", credit_cap=45)["landing"]["lost_days"] >= 1


def test_no_size_under_the_cap_is_reported():
    p = plan(credit_cap=5)
    assert p["advice"]["over_cap"] and "cap" in p["headline"].lower()


def test_an_ai_product_is_paused_and_a_clean_one_ships():
    st = {x["name"]: x["status"] for x in plan()["products"]}
    assert st["clinic_assistant"] == "pause" and st["firmware_watch"] == "clean" and st["payer_claims"] == "correct"


@pytest.mark.parametrize("bad", [
    {"bad_to": "2026-10-01"}, {"bad_from": "2026-12-01", "bad_to": "2026-12-02"}, {"source": "landing.nope"},
    {"column": "nope"}, {"start": "2026-11-01T20:00"}, {"night_from": "03:00", "night_to": "03:00"},
])
def test_impossible_input_is_refused_in_words(bad):
    with pytest.raises((PlanError, ValueError)):
        plan(**bad)


def test_a_source_without_dates_still_gets_a_plan():
    # The clinic list has no date column. Its table is rebuilt, and every month of the scorecard carries the region.
    p = plan(source="landing.clinics", column="region", date_column="", keep_days=None)
    assert {k: v["action"] for k, v in steps(p).items()} == {"dim_clinics": "rebuild", "clinic_scorecard_monthly": "replace_all"}


def test_the_headline_names_the_days_that_stay_wrong():
    p = plan(start="2026-11-21T20:00", credit_cap=100, **QUIET)
    assert "30 Oct cannot be repaired" in p["headline"]
    assert "cannot be repaired" not in plan()["headline"]


def test_an_assistant_that_stays_wrong_is_paused_all_the_same():
    a = next(x for x in plan(keep_days=9)["products"] if x["name"] == "clinic_assistant")
    assert a["status"] == "pause" and a["stays_wrong"] and "pause" in a["message"] and "switched on again by" not in a["message"]


def test_what_cannot_be_repaired_is_not_called_late():
    p = plan(keep_days=2)
    assert not any("late" in r for r in p["reasons"]) and any("stay wrong" in r for r in p["reasons"])
    assert all(x["stays_wrong"] and not x["late"] for x in p["products"] if x["status"] != "clean")


def test_a_message_names_whole_months_and_what_is_still_repaired():
    m = {x["name"]: x["message"] for x in plan(start="2026-11-21T20:00", credit_cap=100, **QUIET)["products"]}
    assert "the month from 1 Oct" in m["clinic_scorecard"] and "30 Oct to 20 Nov" in m["clinic_scorecard"]
    assert "The other days are repaired by" in m["revenue_pack"] and "The other days" not in m["clinic_scorecard"]
    assert "correction for the other days" in m["payer_claims"]


def test_a_larger_size_that_only_shortens_the_delay_is_explained():
    # On 20 Nov every deadline has passed, so no size meets one. More credits buy fewer hours of delay.
    p = plan(today="2026-11-20", start="2026-11-20T20:00", credit_cap=100)
    assert p["advice"]["size"] == "XL" and any("more hours of delay" in r for r in p["reasons"])
    assert not any("No larger size" in r for r in p["reasons"])
    assert "on an X-Large warehouse" in p["headline"]


def test_the_credits_follow_from_the_hours_shown():
    # Medium, by hand: 6+13x27/1.7, 4+13x7/1.7, 5+18x9/1.7, 4+47x4/1.7, 5+13x15/1.7 (+5, split once), 3+13x5/1.7,
    # 4+13x3/1.7, 10+18x18/1.7 = 878.35 minutes at 4 credits an hour
    p = plan()
    assert (p["advice"]["hours"], p["advice"]["rate"], p["advice"]["credits"]) == (14.64, 4, 58.6)
    assert (steps(p)["fct_wear_sessions"]["fixed"], steps(p)["fct_wear_sessions"]["per_day"]) == (6, 27)


# --- the schedule, by hand ---------------------------------------------------------------

T = datetime(2026, 11, 16, 20, 0)
NIGHT = ("01:00", "03:30")


def test_size_speeds_up_the_scan_but_not_the_fixed_part():
    # Small is the base. Medium: 10 + 100/1.7 = 68.8
    assert run_minutes(10, 100, "S", 1.7) == 110
    assert run_minutes(10, 100, "M", 1.7) == pytest.approx(68.82, abs=0.01)
    assert run_minutes(10, 100, "XS", 1.7) == 180


def test_the_earliest_deadline_pulls_its_inputs_forward():
    # c is due first and needs b, so b runs before a although a was listed first.
    jobs = [Job("a", 60, [], datetime(2026, 11, 17, 12)), Job("b", 60, [], None), Job("c", 30, ["b"], datetime(2026, 11, 17, 7))]
    assert [j.name for j in schedule(jobs, T, NIGHT)] == ["b", "c", "a"]


def test_no_job_overlaps_the_nightly_load_and_short_ones_fill_the_gap():
    # a ends 00:00. b needs 90 and would cross 01:00, so it waits for 03:30. c needs 30 and fits.
    jobs = [Job("a", 240, [], datetime(2026, 11, 17, 5)), Job("b", 90, [], datetime(2026, 11, 17, 6)), Job("c", 30, [], None)]
    out = {j.name: (j.start.strftime("%H:%M"), j.end.strftime("%H:%M")) for j in schedule(jobs, T, NIGHT)}
    assert out == {"a": ("20:00", "00:00"), "c": ("00:00", "00:30"), "b": ("03:30", "05:00")}


def test_a_job_that_goes_by_day_is_split_at_the_nightly_load():
    # 10 fixed + 5 x 60. 300 minutes are left: 4 days take 250. The fifth needs 70 and only 50 are left.
    out = schedule([Job("a", 310, [], None, fixed=10, units=5)], T, NIGHT)[0]
    assert [(p.start.strftime("%H:%M"), p.end.strftime("%H:%M"), p.units) for p in out.parts] == [
        ("20:00", "00:10", 4), ("03:30", "04:40", 1)]
    assert out.minutes == 320


def test_a_job_longer_than_a_day_is_marked_not_looped():
    out = schedule([Job("a", 1500, [], None)], T, NIGHT)
    assert out[0].too_long


def test_month_and_date_types():
    assert Inputs(**BASE).bad_from == date(2026, 10, 30)
