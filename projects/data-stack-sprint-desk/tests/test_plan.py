import json
from datetime import date, timedelta

import pytest
from small import MONDAY, daily, every, exposure, model, source, stack

from stackdesk.inputs import InputError, build_facts
from stackdesk.plan import Choices, make_plan


def plan(files, **choices):
    return make_plan(build_facts(files), Choices(**choices))


def row(p, item_id):
    return next(i for i in p["items"] if i["id"] == item_id)


def ids(p, kind):
    return [i["id"] for i in p["items"] if i["kind"] == kind]


def two_marts(**kw):
    """raw deal -> stg -> live and dead; only `live` is read."""
    return stack(models=[model("stg", "source.p.crm.deal"), model("live", "stg"), model("dead", "stg")],
                 sources=[source("deal")], exposures=[exposure("Forecast", "live")],
                 reads=daily("BI", "DW.M.LIVE") + daily("DBT", "DW.M.DEAD"),
                 usage=[("CRM", "crm", "deal", 60, 1_000_000)],
                 **{"queries": every("stg", "WH", 1, 60) + every("dead", "WH", 1, 600, offset=1200), **kw})


def test_only_what_nobody_needs_downstream_may_be_stopped():
    p = plan(two_marts())
    assert ids(p, "stop") == ["stop:dead"]
    assert row(p, "stop:dead")["nodes"] == ["model.p.dead"]  # stg feeds a live mart; dbt's own reads are not use


def test_the_saving_is_the_bill_replayed_without_the_job():
    # Each hour: stg 60 s + 60 s idle, dead 600 s + 60 s idle. One credit an hour at 3.00, over a 30.4 day month.
    s = row(plan(two_marts()), "stop:dead")
    days = (168 * 3600 - 3600 + 1800) / 86400
    assert s["saving_alone"] == pytest.approx(168 * 660 / 3600 * 3 * 30.4 / days, abs=0.01)


def test_a_raw_table_nobody_modelled_is_found_and_priced_at_the_last_tier():
    f = two_marts()
    f["connector_usage.csv"] += "\nCRM,crm,note,60,2000000"
    s = row(plan(f), "stop:crm.note")
    assert s["saving_alone"] == 200  # 2 million rows at 100; the first million at 500 stays with `deal`
    assert s["share_of_bill"] == pytest.approx(700 * 2 / 3, abs=0.01)


def test_a_quarterly_reader_is_kept_and_a_reader_who_stopped_is_not():
    quarterly = [(d, "CFO_ANALYST", "DW.M.DEAD") for d in
                 (date(2026, 1, 8), date(2026, 4, 8), date(2026, 7, 8), date(2026, 10, 8))]
    f = two_marts()
    f["reads.csv"] += "".join(f"\n{d},{u},{o},3" for d, u, o in quarterly)
    p = plan(f, window_days=45)
    assert ids(p, "stop") == []
    reader = next(r for r in p["readers"] if r["state"] == "seasonal")
    assert reader["next_read"] == "2027-01-07"  # gaps 90, 91, 92 days: median 91 after 8 October
    f = two_marts()
    f["reads.csv"] += "\n2026-07-08,CFO_ANALYST,DW.M.DEAD,3"
    assert ids(plan(f, window_days=45), "stop") == ["stop:dead"]


def test_an_undeclared_service_reader_keeps_its_table():
    f = two_marts()
    f["reads.csv"] += "\n2026-12-06,ASSISTANT_SVC,DW.M.DEAD,1"
    p = plan(f)
    assert ids(p, "stop") == []
    assert next(r for r in p["readers"] if not r["declared"])["users"] == ["ASSISTANT_SVC"]


def test_stopping_it_anyway_names_who_breaks_and_is_undone():
    p = plan(two_marts(), stop_anyway=["exposure.p.Forecast"])
    assert [b["name"] for b in p["broken"]] == ["Forecast"]
    # The dead mart hangs off the stopped staging model, so dbt needs it disabled too.
    assert set(row(p, "anyway:exposure.p.Forecast")["nodes"]) == {
        "source.p.crm.deal", "model.p.stg", "model.p.live", "model.p.dead"}
    assert plan(two_marts())["broken"] == []


def test_a_declared_but_unread_dashboard_is_a_question_until_the_owner_answers():
    f = two_marts()
    f["reads.csv"] = "READ_DAY,USER_NAME,OBJECT_NAME,READS\n2026-05-01,BI,DW.M.LIVE,1\n2026-12-06,X,OTHER.A.B,1"
    ask = plan(f)["questions"][0]
    assert ask["owner"] == "Forecast owner" and ask["last_read"] == "2026-05-01"
    assert ids(plan(f), "stop") == ["stop:dead"]
    dropped = plan(f, answers={"exposure.p.Forecast": "drop"})
    assert len(row(dropped, ids(dropped, "stop")[0])["nodes"]) == 4 and dropped["broken"] == []
    assert plan(f, answers={"exposure.p.Forecast": "keep"})["questions"][0]["answer"] == "keep"


def test_reads_that_do_not_cover_the_window_stop_nothing():
    f = two_marts()
    f["reads.csv"] = "READ_DAY,USER_NAME,OBJECT_NAME,READS\n2026-12-01,BI,DW.M.LIVE,1"
    p = plan(f, window_days=45)
    assert ids(p, "stop") == [] and any("45 days" in w for w in p["warnings"])


def test_a_load_is_slowed_to_half_the_tightest_promise_and_rows_are_not_saved():
    f = two_marts(queries=every("crm.deal", "WH", 1, 60))
    f["manifest.json"] = f["manifest.json"].replace('"fresh_within_hours": 24', '"fresh_within_hours": 8')
    s = row(plan(f), "slow-load:CRM")
    assert s["to_hours"] == 4
    # 168 loads of 60 s become 42 that carry the work of four: 168 x 60 s of idle becomes 42 x 60 s.
    days = (167 * 3600 + 60) / 86400
    assert s["saving_alone"] == pytest.approx(126 * 60 / 3600 * 3 * 30.4 / days, abs=0.01)


def failing(node, start_hours):
    return [(node, "WH", MONDAY - timedelta(hours=h), 60, "FAIL") for h in start_hours]


def test_failures_are_ranked_by_hours_late_for_a_reader_not_by_count():
    # `live` builds nightly and misses two nights; `stg` fails 20 times but succeeds every hour in between.
    nights = [(n, "WH", MONDAY - timedelta(hours=24 * d + 4), 60, "SUCCESS") for d in (6, 5, 4, 3, 2) for n in ["live"]]
    f = two_marts(queries=every("stg", "WH", 1, 60) + nights + failing("live", [28, 4])
                  + failing("stg", [h + .5 for h in range(20)]))
    p = plan(f)
    assert ids(p, "fix") == ["fix:live"]
    # Last good build ended 52 h - 60 s before the newest query (05:30:60), promise 24 h.
    assert row(p, "fix:live")["hours_late"] == pytest.approx(27.5, abs=0.1)
    assert row(p, "fix:live")["late_now"] is True
    assert [(x["name"], x["failures"]) for x in p["harmless"]] == [("stg", 20)]


def test_a_failing_job_that_nobody_reads_is_stopped_not_fixed():
    p = plan(two_marts(queries=every("dead", "WH", 1, 60) + failing("dead", range(1, 9))))
    assert ids(p, "fix") == [] and row(p, "stop:dead")["failures"] == 8


def people(*rows):
    return {"people": [dict(zip(("name", "hours", "knows", "learning"), r, strict=False)) for r in rows]}


def broken_stack(**team):
    return two_marts(queries=every("dead", "WH", 1, 600) + every("live", "WH", 24, 60)[:4]
                     + failing("live", [30, 6]), team=team)


def test_scarce_hours_go_to_what_the_leader_puts_first():
    f = broken_stack(**people(("Ada", 9, ["crm", "dbt", "snowflake"])))
    trust, money = plan(f), plan(f, priority="money")
    assert row(trust, "fix:live")["chosen"] and not row(trust, "stop:dead")["chosen"]
    assert row(money, "stop:dead")["chosen"] and not row(money, "fix:live")["chosen"]
    assert "hours" in row(trust, "stop:dead")["why_not"]


def test_work_only_one_overloaded_person_knows_is_paired_with_who_is_learning_it():
    f = broken_stack(**people(("Ada", 5, ["crm"]), ("Ben", 9, ["jira"], ["crm"])))
    # An 8 hour fix: Ada has 5. Paired it costs her 4 and Ben 8.
    assert row(plan(f), "fix:live")["who"] == [{"name": "Ada", "hours": 4}, {"name": "Ben", "hours": 8}]
    f = broken_stack(**people(("Ada", 5, ["crm"]), ("Ben", 9, ["jira"])))
    assert not row(plan(f), "fix:live")["chosen"]


def test_a_forced_item_goes_first_and_a_removed_one_stays_out():
    f = broken_stack(**people(("Ada", 9, ["crm", "dbt", "snowflake"])))
    assert row(plan(f, pins={"stop:dead": True}), "stop:dead")["chosen"]
    assert row(plan(f, pins={"fix:live": False}), "fix:live")["why_not"] == "You took it out."


def test_work_that_does_not_pay_back_in_a_year_is_left():
    prices = {"credit": 3.0, "engineer_hour": 100000, "connector_rows": [{"per_million": 1}]}
    s = row(plan(two_marts(team={"prices": prices})), "stop:dead")
    assert not s["chosen"] and "pay back" in s["why_not"]


@pytest.mark.parametrize("name,text,says", [
    ("manifest.json", "{not json", "not valid JSON"),
    ("manifest.json", '{"nodes": []}', "nodes"),
    ("query_history.csv", "A,B\n1,2", "START_TIME"),
    ("query_history.csv", "START_TIME,END_TIME,WAREHOUSE_NAME,EXECUTION_STATUS\nyesterday,now,WH,SUCCESS", "line 2"),
    ("query_history.csv", "START_TIME,END_TIME,WAREHOUSE_NAME,EXECUTION_STATUS\n0001-01-01T00:00:00+14:00,"
                          "0001-01-02,WH,SUCCESS", "line 2"),
    ("warehouses.csv", "x" * 200_000, "field larger"),
    ("connector_usage.csv", "CONNECTOR,SCHEMA_NAME,TABLE_NAME,SYNC_MINUTES,PAID_ROWS\nA,b,c,60,-4", "line 2"),
    ("warehouses.csv", "NAME,SIZE,AUTO_SUSPEND\nWH,Huge,60", "Huge"),
    ("team.yaml", "people: 4", "people"),
    ("team.yaml", "a: &x [1]\nb: *x", "aliases"),
])
def test_bad_files_are_refused_with_the_file_and_the_reason(name, text, says):
    with pytest.raises(InputError) as e:
        build_facts({**two_marts(), name: text})
    assert e.value.problems[0]["file"] == name and says in e.value.problems[0]["problem"]


def test_raw_query_text_is_enough_to_find_the_dbt_node_and_the_loaded_table():
    f = two_marts()
    f["query_history.csv"] = (
        "START_TIME,END_TIME,WAREHOUSE_NAME,EXECUTION_STATUS,QUERY_TEXT\n"
        '2026-12-01 02:00:00.000 -0800,2026-12-01 02:01:00.000 -0800,WH,SUCCESS,'
        '"create table x /* {""app"": ""dbt"", ""node_id"": ""model.p.dead""} */"\n'
        '2026-12-02 02:00:00,2026-12-02 02:01:00,WH,SUCCESS,"MERGE INTO ""RAW"".""CRM"".""DEAL"" USING y"')
    facts = build_facts(f)
    assert [r.node for r in facts.runs] == ["model.p.dead", "source.p.crm.deal"]
    assert facts.runs[0].start == 1796119200  # 10:00 UTC


def test_savings_are_chosen_as_a_set_because_each_alone_changes_nothing():
    # Two jobs of 300 s take turns, so a warehouse with a 300 s suspend never sleeps while either one runs.
    f = two_marts(queries=[(n, "WH", MONDAY - timedelta(seconds=600 * k - 300 * m), 300, "SUCCESS")
                           for k in range(1, 200) for m, n in enumerate(["dead", "older"])],
                  warehouses=[("WH", "X-Small", 300), ("OTHER", "X-Small", 60)],
                  team={"pipeline_users": ["DBT", "LOADER"], "hours": {"stop": 3, "setting": 90}})
    m = f["manifest.json"].replace('"model.p.dead": {', '"model.p.older": ' + json.dumps(
        model("older")) + ', "model.p.dead": {', 1)
    p = plan({**f, "manifest.json": m})
    a, b = row(p, "stop:dead"), row(p, "stop:older")
    assert a["chosen"] and b["chosen"]
    assert a["saving_alone"] + b["saving_alone"] < p["bill_parts"][0]["now"] * 0.01
    assert p["bill_parts"][0]["after"] == 0


def test_a_model_that_fails_now_and_then_is_not_slowed():
    # Hourly it recovers within the hour. Every 12 h, one failure would already miss a 24 h promise.
    steady = two_marts(queries=every("live", "WH", 1, 60) + every("stg", "WH", 1, 60))
    shaky = two_marts(queries=every("live", "WH", 1, 60) + every("stg", "WH", 1, 60) + failing("live", [50.5]))
    assert row(plan(steady), "slow-build:1h-to-12h")["nodes"] == ["model.p.live", "model.p.stg"]
    assert row(plan(shaky), "slow-build:1h-to-12h")["nodes"] == ["model.p.stg"]


def test_the_other_priority_is_worked_out_too():
    f = broken_stack(**people(("Ada", 9, ["crm", "dbt", "snowflake"])))
    other = plan(f)["other"]
    assert other["priority"] == "money" and other["saving"] == pytest.approx(plan(f, priority="money")["saving"])
    assert other["left_broken"] == ["live"] and plan(f, priority="money")["other"]["left_broken"] == []


def test_unread_jobs_that_save_nothing_alone_are_still_compared_together():
    # Three overlapping jobs hold the warehouse open all week; without any one of them the other two still do.
    names = ["a", "b", "c"]
    f = stack(models=[model(n) for n in names], reads=daily("BI", "X.Y.Z"),
              queries=[(n, "WH", MONDAY - timedelta(seconds=300 * k), 900, "SUCCESS")
                       for k in range(1, 1000) for n in names], warehouses=[("WH", "X-Small", 60)])
    p = plan(f)
    assert [round(i["saving_alone"], 2) for i in p["items"]] == [0, 0, 0]
    assert all(i["chosen"] for i in p["items"]) and p["bill_after"] == 0


def test_a_slower_load_leaves_room_for_the_build_that_follows_it():
    # Built once a day, promised within 24 h: the build alone uses the promise up, so no slower load can keep it.
    nightly = every("stg", "WH", 24, 60) + every("live", "WH", 24, 60, offset=60)
    p = plan(two_marts(queries=every("crm.deal", "WH", 1, 60) + nightly))
    assert ids(p, "slow-load") == []
    hourly = every("stg", "WH", 1, 60) + every("live", "WH", 1, 60, offset=60)
    p = plan(two_marts(queries=every("crm.deal", "WH", 1, 60) + hourly))
    assert row(p, "slow-load:CRM")["to_hours"] == 12


def test_a_model_is_not_built_less_often_when_its_load_already_uses_the_promise():
    f = two_marts(queries=every("live", "WH", 1, 60) + every("stg", "WH", 1, 60))
    f["connector_usage.csv"] = f["connector_usage.csv"].replace("deal,60,", "deal,1080,")
    # 24 h promised, 18 h between loads, 1 h for the other hourly model: 5 h are left.
    assert ids(plan(f), "slow-build") == ["slow-build:1h-to-4h"]
    f["connector_usage.csv"] = f["connector_usage.csv"].replace("deal,1080,", "deal,1440,")
    assert ids(plan(f), "slow-build") == []


def test_several_statements_of_one_build_are_one_run():
    # An incremental model first fills a temporary table, then merges. Here the merge fails on the last two nights.
    nights = [(d, MONDAY - timedelta(hours=24 * d + 4)) for d in range(6, -1, -1)]
    nights = [q for d, at in nights for q in (
        ("live", "WH", at, 60, "SUCCESS"),
        ("live", "WH", at + timedelta(seconds=61), 30, "FAIL" if d < 2 else "SUCCESS"))]
    p = plan(two_marts(queries=every("stg", "WH", 1, 60) + nights))
    assert row(p, "fix:live")["failures"] == 2 and row(p, "fix:live")["late_now"]
    hourly = every("live", "WH", 1, 60) + every("live", "WH", 1, 30, offset=61)
    s = row(plan(two_marts(queries=hourly)), "slow-build:1h-to-12h")
    assert s["from_hours"] == 1 and s["nodes"] == ["model.p.live"]


def test_the_same_reader_stopped_twice_is_one_item():
    p = plan(two_marts(), stop_anyway=["exposure.p.Forecast", "exposure.p.Forecast"])
    assert ids(p, "anyway") == ["anyway:exposure.p.Forecast"]
