"""Five nights worked out by hand on a small graph: a -> b -> c and x -> c; c feeds the 06:00 delivery."""
import pytest

from sprintdesk.causes import find_causes
from sprintdesk.inputs import InputError, parse_manifest, parse_oncall, parse_runs


def model(name, parents=(), **meta):
    return {"name": name, "resource_type": "model", "meta": meta,
            "depends_on": {"nodes": [f"model.p.{x}" for x in parents]}}


MANIFEST = {
    "nodes": {f"model.p.{n}": model(n, up) for n, up in {"a": [], "x": [], "b": ["a"], "c": ["b", "x"]}.items()},
    "sources": {},
    "exposures": {"exposure.p.leads": {"name": "leads", "label": "Lead delivery",
                                       "meta": {"deadline": "06:00", "late_cost": 100},
                                       "depends_on": {"nodes": ["model.p.c"]}}},
}
HEAD = "logical_date,task_id,try_number,max_tries,state,start_date,end_date\n"
ONCALL = "run_date,task,engineer,hours\n"


def ok(day, **ends):
    """A clean night. Each task runs 10 minutes unless told otherwise."""
    times = {"a": ("04:00", "04:10"), "x": ("04:00", "04:10"), "b": ("04:10", "04:20"), "c": ("04:20", "04:30")} | ends
    return [f"{day},{t},1,2,success,{day}T{s},{day}T{e}" for t, (s, e) in times.items()]


def broke(day, task, back):
    """Three automatic tries fail, then someone clears the task and it works."""
    tries = [f"{day},{task},{n},2,failed,{day}T04:0{n},{day}T04:0{n}" for n in (1, 2, 3)]
    return tries + [f"{day},{task},4,5,success,{day}T{back},{day}T{back}"]


def run(rows, oncall=""):
    graph = parse_manifest(MANIFEST)
    return find_causes(graph, parse_runs(HEAD + "\n".join(rows), graph), parse_oncall(ONCALL + oncall))


CLEAN = ok("2026-09-01") + ok("2026-09-02") + ok("2026-09-03")


def test_hours_logged_on_the_last_table_are_charged_to_the_task_that_broke_first():
    day = "2026-09-04"
    rows = CLEAN + broke(day, "a", "09:00") + [r for r in ok(day, b=("09:00", "09:10"), c=("09:10", "09:20"))
                                              if ",a," not in r]
    rows.append(f"{day},b,1,2,upstream_failed,,")
    # b was held back once and then ran as try 2
    rows = [r.replace(",b,1,2,success", ",b,2,2,success") for r in rows if r not in CLEAN] + CLEAN
    found = run(rows, f"{day},c,Imani,2")
    assert list(found.causes) == ["a"]
    a = found.causes["a"]
    assert a.hours == 2 and a.logged_as == {"c": 2} and a.handlers == {"Imani": 2}
    assert a.late == {"leads": 1} and a.incidents[0].how == "failed"


def test_a_test_failing_downstream_of_a_broken_task_is_not_a_second_cause():
    day = "2026-09-04"
    rows = CLEAN + broke(day, "a", "05:00") + broke(day, "c", "05:30")
    rows += [r for r in ok(day, b=("05:00", "05:10")) if ",b," in r or ",x," in r]
    assert run(rows, f"{day},c,Teo,1").causes.keys() == {"a"}


def test_a_retry_that_heals_itself_costs_nobody_anything():
    day = "2026-09-04"
    rows = CLEAN + [r for r in ok(day) if ",b," not in r]
    rows += [f"{day},b,1,2,failed,{day}T04:10,{day}T04:11", f"{day},b,2,2,success,{day}T04:11,{day}T04:20"]
    found = run(rows)
    assert found.causes == {} and found.healed == {"b": 1}


def test_a_slow_task_is_blamed_not_the_table_that_finished_last():
    day = "2026-09-04"
    found = run(CLEAN + ok(day, b=("04:10", "06:10"), c=("06:10", "06:20")), f"{day},c,Imani,3")
    b = found.causes["b"]
    assert (b.hours, b.late, b.incidents[0].how) == (3, {"leads": 1}, "slow")


def test_two_independent_breaks_split_the_hours():
    day = "2026-09-04"
    rows = CLEAN + broke(day, "a", "05:00") + broke(day, "x", "05:00")
    rows += [r for r in ok(day, b=("05:00", "05:10"), c=("05:10", "05:20")) if ",b," in r or ",c," in r]
    found = run(rows, f"{day},c,Ruth,4")
    assert {k: v.hours for k, v in found.causes.items()} == {"a": 2, "x": 2}


def test_hours_the_run_history_cannot_explain_stay_visible():
    found = run(CLEAN, "2026-09-02,c,Imani,1\n2026-09-02,something_else,Teo,2")
    assert found.causes == {} and found.unexplained == {"Imani": 1, "Teo": 2}


def test_wrong_files_are_refused_with_the_line():
    graph = parse_manifest(MANIFEST)
    with pytest.raises(InputError, match="missing column.*state"):
        parse_runs("logical_date,task_id\n", graph)
    with pytest.raises(InputError, match="line 2.*yesterday"):
        parse_runs(HEAD + "yesterday,a,1,2,success,,", graph)
    with pytest.raises(InputError, match="more than one run"):
        parse_runs(HEAD + "\n".join(ok("2026-09-01") * 2), graph)
    with pytest.raises(InputError, match="line 2.*hours"):
        parse_oncall(ONCALL + "2026-09-01,c,Imani,nan")
    loop = {"nodes": {"model.p.a": model("a", ["b"]), "model.p.b": model("b", ["a"])}}
    with pytest.raises(InputError, match="loop"):
        parse_manifest(loop)
