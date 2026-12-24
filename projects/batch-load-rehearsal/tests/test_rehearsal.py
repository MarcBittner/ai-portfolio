"""Expected numbers were worked out by hand from the sample files, before the engine existed."""

import pytest

from loadrehearsal import engine, sample

DECIDED = {
    "renamed:filling:units_good": "good_units",
    "unmatched:complaints:C-91": "EB-26-0317",
    "empty:coldstore": "load",
}


def run(rule="newest_with_markers", decisions=DECIDED, files=None, loaded=False):
    return engine.rehearse(files or sample.tonight(), sample.RULES[rule]["sql"], decisions, loaded=loaded)


def wrong(report):
    return {r["id"]: r["wrong"] for r in report["runs"]}


def ids(report, run_id):
    return {w["record_id"] for r in report["runs"] if r["id"] == run_id for w in r["records"]}


def answers(report, side="after"):
    return {b["batch_id"]: b[side] and b[side]["answer"] for b in report["batches"]}


@pytest.mark.parametrize(
    "rule,expected",
    [
        ("append", {"once": 10}),
        ("last_file_wins", {"once": 1, "twice": 1, "crash": 1, "reversed": 0, "backfill": 5, "rebuild": 1}),
        ("newest_hard_delete", {"once": 0, "twice": 0, "crash": 0, "reversed": 0, "backfill": 2, "rebuild": 0}),
        ("newest_with_markers", {"once": 0, "twice": 0, "crash": 0, "reversed": 0, "backfill": 0, "rebuild": 0}),
    ],
)
def test_wrong_records_per_rule(rule, expected):
    got = wrong(run(rule))
    assert {k: got[k] for k in expected} == expected


def test_inherited_rule_hides_the_failed_lab_test():
    report = run("last_file_wins")
    assert ids(report, "once") == {"L-317-E"}
    batch = next(b for b in report["batches"] if b["batch_id"] == "EB-26-0317")
    assert batch["after"]["answer"] == "Shipped, tests passed"
    assert batch["should"]["answer"] == "Shipped, lab test failed"
    assert not report["can_load"]


def test_hard_delete_brings_back_the_erased_complaint_on_backfill():
    report = run("newest_hard_delete")
    assert ids(report, "backfill") == {"C-88", "PO-7020"}
    assert {w["problem"] for r in report["runs"] for w in r["records"]} == {"Deleted record is back"}


def test_answers_after_the_right_load():
    report = run()
    assert report["can_load"]
    assert answers(report, "before") == {
        "EB-26-0308": "Shipped, tests passed",
        "EB-26-0311": "Shipped, tests passed",
        "EB-26-0312": "Shipped, ran too warm",
        "EB-26-0315": "Shipped, tests passed",
        "EB-26-0317": "Shipped, tests passed",
        "EB-26-0319": "Tests passed, not shipped",
        "EB-26-0320": "Planned",
        "EB-26-0322": "Planned",
        "EB-26-0324": None,
    }
    assert answers(report) == {
        "EB-26-0308": "Shipped, tests passed",
        "EB-26-0311": "Shipped, tests passed",
        "EB-26-0312": "Shipped, ran too warm",
        "EB-26-0315": "Shipped, tests passed",
        "EB-26-0317": "Shipped, lab test failed",
        "EB-26-0319": "Tests passed, not shipped",
        "EB-26-0320": None,
        "EB-26-0322": "Tests passed, not shipped",
        "EB-26-0324": "Filled, waiting for the lab",
    }
    complaints = {b["batch_id"]: b["after"]["complaints"] for b in report["batches"] if b["after"]}
    assert complaints == {
        "EB-26-0308": 2,
        "EB-26-0311": 0,
        "EB-26-0312": 1,
        "EB-26-0315": 1,
        "EB-26-0317": 1,
        "EB-26-0319": 0,
        "EB-26-0322": 0,
        "EB-26-0324": 0,
    }


def test_receipt_and_second_load():
    # 35 live records before tonight; 7 new, 3 changed and 2 deleted leave 30 as they were and 40 live
    first = run()["receipt"]
    assert first == {"added": 7, "changed": 3, "deleted": 2, "same": 30}
    assert run(loaded=True)["receipt"] == {"added": 0, "changed": 0, "deleted": 0, "same": 40}


def test_marker_that_keeps_the_details_is_caught():
    sql = sample.RULES["newest_with_markers"]["sql"]
    leaky = (
        "UPDATE events SET is_deleted = true, version = incoming.version FROM incoming WHERE "
        "events.feed = incoming.feed AND events.record_id = incoming.record_id AND incoming.is_deleted "
        "AND incoming.version > events.version;\n" + sql
    )
    report = engine.rehearse(sample.tonight(), leaky, DECIDED)
    once = next(r for r in report["runs"] if r["id"] == "once")
    assert {(w["record_id"], w["problem"]) for w in once["records"]} == {
        ("C-88", "Deleted, but its details are still stored"),
        ("PO-7020", "Deleted, but its details are still stored"),
    }


def test_no_patient_data_reaches_a_table_or_the_report():
    text = str(run(decisions={})) + str(run())
    for private in ("Ada Placeholder", "Noa Dummy", "1957-01-12", "Both eyes are red"):
        assert private not in text


@pytest.mark.parametrize(
    "sql,says",
    [
        ("SELEC 1", "syntax"),
        ("", "empty"),
        ("COPY events TO '/tmp/x.csv'", "INSERT, UPDATE, DELETE or MERGE"),
        ("DELETE FROM staged", "only events and incoming"),
        ("INSERT INTO events SELECT * FROM read_csv('/etc/passwd')", "disabled"),
        ("UPDATE nothing SET a = 1", "nothing"),
        ("INSERT INTO events SELECT i.* FROM incoming i, range(100000000)", "too"),
    ],
)
def test_bad_sql_is_reported_and_blocks(sql, says):
    report = engine.rehearse(sample.tonight(), sql, DECIDED)
    assert says.lower() in report["rule_error"].lower()
    assert not report["can_load"]
