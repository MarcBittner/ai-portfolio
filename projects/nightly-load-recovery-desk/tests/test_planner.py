"""Expected values here were worked out on paper from the runbook, not copied from the program."""
from datetime import datetime

import pytest

from loaddesk import sample
from loaddesk.inputs import InputError, parse_rows, parse_run, parse_runbook
from loaddesk.planner import handover, make_plan


def book(tasks: str) -> str:
    return "timezone: UTC\nrun_date: 2026-03-17\ntasks:\n" + tasks


def run_json(**tasks) -> str:
    items = []
    for name, (state, start, end) in tasks.items():
        full = [f"2026-03-18T{t}:00+00:00" if t else None for t in (start, end)]
        items.append({"dag_id": "d", "task_id": name, "state": state, "start_date": full[0], "end_date": full[1]})
    import json

    return json.dumps({"task_instances": items})


def plan_for(tasks: str, run: str, rows: str = "", now: str = "2026-03-18T06:00", workers: int = 1, accept=()):
    rb = parse_runbook(book(tasks))
    return make_plan(rb, parse_run(run), parse_rows(rows), datetime.fromisoformat(now), workers, set(accept))


def sample_plan(now="2026-03-18T06:40", workers=2, accept=()):
    rb = parse_runbook(sample.RUNBOOK)
    return make_plan(rb, parse_run(sample.RUN), parse_rows(sample.ROWS), datetime.fromisoformat(now), workers,
                     set(accept))


def verdicts(plan):
    return {t["name"]: t["verdict"] for t in plan["tasks"]}


def ends(plan):
    return {s["task"]: s["end"][11:16] for s in plan["steps"]}


def report(plan, name):
    return next(r for r in plan["reports"] if r["name"] == name)


def test_sample_verdicts():
    assert verdicts(sample_plan()) == {
        "sync_crm_accounts": "fine",
        "sync_erp_orders": "short",
        "load_distributor_costs": "failed",
        "sync_warehouse_stock": "fine",
        "load_shipments": "fine",
        "stg_orders": "bad_input",
        "stg_costs": "not_run",
        "fct_order_margin": "not_run",
        "fct_open_backlog": "bad_input",
        "fct_stock_position": "old_input",
        "send_booking_file": "sent",
    }


def test_sample_schedule_with_two_workers():
    plan = sample_plan()
    assert ends(plan) == {
        "sync_erp_orders": "06:58", "load_distributor_costs": "06:52", "stg_costs": "06:55",
        "fct_stock_position": "07:00", "stg_orders": "07:02", "fct_open_backlog": "07:08",
        "fct_order_margin": "07:11",
    }
    assert {r["name"]: (r["status"], r["spare"]) for r in plan["reports"]} == {
        "open_backlog_report": ("on_time", 22), "shipments_report": ("fine", None),
        "daily_margin_report": ("on_time", 49), "stock_report": ("on_time", 90),
    }


def test_one_worker_at_0710_gives_up_the_report_that_is_lost_anyway():
    # By deadline alone, backlog goes first, still misses 07:30 (07:38) and makes margin miss 08:00 (08:02).
    plan = sample_plan("2026-03-18T07:10", 1)
    assert plan["given_up"] == ["open_backlog_report"]
    assert report(plan, "daily_margin_report")["ready"][11:16] == "07:56"
    assert report(plan, "daily_margin_report")["status"] == "on_time"
    assert report(plan, "open_backlog_report")["status"] == "late"
    assert report(plan, "open_backlog_report")["ready"][11:16] == "08:07"


def test_report_that_already_went_out_is_named():
    plan = sample_plan("2026-03-18T07:40", 2)
    assert report(plan, "open_backlog_report")["status"] == "out"
    assert report(plan, "open_backlog_report")["ready"][11:16] == "08:08"


def test_append_is_cleared_first_only_when_rows_may_have_landed():
    tasks = """
  a: {needs: [], writes: append, table: raw.a, batch_column: load_date, minutes: 5, owner: x}
  b: {needs: [], writes: append, table: raw.b, batch_column: load_date, minutes: 5, owner: x}
"""
    plan = plan_for(tasks, run_json(a=("failed", "02:00", "02:05"), b=("upstream_failed", None, None)))
    steps = {s["task"]: s for s in plan["steps"]}
    assert steps["a"]["action"] == "clear_then_load"
    assert "delete from raw.a where load_date = '2026-03-17';" in steps["a"]["commands"]
    assert steps["b"]["action"] == "rerun"


@pytest.mark.parametrize("writes", ["writes: append, table: raw.a", "table: raw.a"])
def test_unsafe_or_unknown_write_stops_the_chain(writes):
    tasks = f"""
  a: {{needs: [], {writes}, minutes: 5, owner: x}}
  b: {{needs: [a], writes: replace, table: m.b, minutes: 5, owner: x}}
  c: {{needs: [], writes: replace, table: m.c, minutes: 5, owner: x}}
  r: {{needs: [b], refresh_at: "08:00", owner: x}}
"""
    plan = plan_for(tasks, run_json(a=("failed", "02:00", "02:05"), b=("upstream_failed", None, None),
                                    c=("failed", "02:00", "02:01")))
    assert [s["task"] for s in plan["steps"]] == ["c"]
    assert [b["task"] for b in plan["blocked"]] == ["a", "b"]
    assert report(plan, "r")["status"] == "blocked"


def test_a_file_that_was_sent_is_never_sent_again_but_one_that_was_not_goes_once():
    tasks = """
  a: {needs: [], writes: replace, table: m.a, minutes: 5, owner: x}
  s: {needs: [a], writes: sends, minutes: 1, owner: x}
"""
    sent = plan_for(tasks, run_json(a=("success", "03:00", "03:05"), s=("success", "02:00", "02:01")))
    assert verdicts(sent)["s"] == "sent" and sent["steps"] == []
    waiting = plan_for(tasks, run_json(a=("failed", "02:00", "02:05"), s=("upstream_failed", None, None)))
    assert [(s["task"], s["action"]) for s in waiting["steps"]] == [("a", "rerun"), ("s", "send")]
    unsure = plan_for(tasks, run_json(a=("success", "02:00", "02:05"), s=("failed", "02:06", "02:07")))
    assert unsure["steps"] == [] and unsure["blocked"][0]["task"] == "s"


ROWS = "task,run_date,rows\n" + "".join(f"a,2026-03-{d},{n}\n" for d, n in
                                        [(11, 100), (12, 90), (13, 110), (16, 100)])
ONE = "\n  a: {needs: [], writes: replace, table: m.a, minutes: 5, owner: x}\n"


@pytest.mark.parametrize("tonight,verdict", [(70, "fine"), (69, "short"), (150, "fine"), (151, "high"), (0, "short")])
def test_volume_limits_are_70_and_150_percent_of_the_median(tonight, verdict):
    plan = plan_for(ONE, run_json(a=("success", "02:00", "02:05")), ROWS + f"a,2026-03-17,{tonight}\n")
    assert verdicts(plan)["a"] == verdict


def test_three_nights_are_too_few_to_judge_volume():
    few = "task,run_date,rows\na,2026-03-13,100\na,2026-03-14,100\na,2026-03-16,100\na,2026-03-17,1\n"
    assert verdicts(plan_for(ONE, run_json(a=("success", "02:00", "02:05")), few))["a"] == "fine"


def test_accepting_a_count_clears_everything_built_on_it():
    plan = sample_plan(accept=["sync_erp_orders"])
    v = verdicts(plan)
    assert v["sync_erp_orders"] == "fine" and v["stg_orders"] == "fine" and v["send_booking_file"] == "fine"
    assert report(plan, "open_backlog_report")["status"] == "fine"
    assert v["load_distributor_costs"] == "failed"


def test_running_task_is_waited_for_and_holds_a_worker():
    tasks = """
  a: {needs: [], writes: replace, table: m.a, minutes: 30, owner: x}
  b: {needs: [a], writes: replace, table: m.b, minutes: 5, owner: x}
  c: {needs: [], writes: replace, table: m.c, minutes: 5, owner: x}
"""
    plan = plan_for(tasks, run_json(a=("running", "05:50", None), c=("failed", "02:00", "02:01")))
    assert plan["steps"][0]["action"] == "wait"
    assert ends(plan) == {"a": "06:20", "c": "06:25", "b": "06:30"}


def test_gaps_name_what_only_one_person_knows():
    gaps = sample_plan()["gaps"]
    assert {"task": "fct_stock_position", "gap": "No owner"} in gaps
    plan = plan_for(ONE, run_json(a=("success", "02:00", "02:05"), zz=("failed", "02:00", "02:01")))
    assert {"task": "zz", "gap": "Ran last night (failed) but is not in the runbook"} in plan["gaps"]


def test_handover_names_every_changed_task_and_report():
    text = handover(sample_plan())
    for word in ("load_distributor_costs", "send_booking_file", "Finance", "07:11", "fct_stock_position"):
        assert word in text


@pytest.mark.parametrize("text,words", [
    ("", "empty"),
    ("tasks: [", "line"),
    (book("\n  a: {needs: [b]}\n"), "'b'"),
    (book("\n  a: {needs: [b]}\n  b: {needs: [a]}\n"), "circle"),
    (book("\n  a: {needs: [], writes: upsert}\n"), "upsert"),
    (book("\n  a: {needs: [], minutes: soon}\n"), "minutes"),
    (book("\n  a: {needs: [], writes: append, table: 'x; drop table y'}\n"), "table"),
    (book("\n  a: {needs: [], refresh_at: '25:00'}\n"), "refresh_at"),
    ("x: &a [1]\ny: *a\n", "alias"),
    ("[" * 5000, "nested"),
    ("timezone: Mars/Base\nrun_date: 2026-03-17\ntasks: {a: {needs: []}}", "Mars/Base"),
])
def test_wrong_runbook_says_what_is_wrong(text, words):
    with pytest.raises(InputError) as e:
        parse_runbook(text)
    assert words in str(e.value)


def test_unquoted_time_after_ten_is_read_as_a_time():
    rb = parse_runbook(book("\n  r: {needs: [], refresh_at: 10:30}\n"))
    assert rb.tasks["r"].refresh_at.strftime("%H:%M") == "10:30"


@pytest.mark.parametrize("text", ["", "{", "[]", "3", '{"task_instances": [{"state": "success"}]}',
                                  '{"task_instances": [{"task_id": "a", "state": "exploded"}]}',
                                  '{"task_instances": [{"task_id": "a", "state": "success", "end_date": "noon"}]}'])
def test_wrong_run_is_refused(text):
    with pytest.raises(InputError):
        parse_run(text)


def test_mapped_task_counts_as_failed_when_one_part_failed():
    run = '[{"task_id":"a","map_index":0,"state":"success"},{"task_id":"a","map_index":1,"state":"failed"}]'
    assert parse_run(run).tasks["a"].state == "failed"


@pytest.mark.parametrize("text", ["a,b\n1,2\n", "task,run_date,rows\na,2026-03-17,many\n",
                                  "task,run_date,rows\na,17 March,3\n", "task,run_date,rows\na,2026-03-17,-4\n"])
def test_wrong_rows_are_refused(text):
    with pytest.raises(InputError):
        parse_rows(text)


def test_a_report_behind_a_failed_task_is_held_until_that_task_went_through():
    assert "Hold it until load_distributor_costs" in report(sample_plan(), "daily_margin_report")["advice"]
    assert "Leave the refresh on" in report(sample_plan(), "stock_report")["advice"]
