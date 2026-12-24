"""Runs against real PostgreSQL databases. The expected counts are worked out from the sample and the morning's work."""

import io
import zipfile

import psycopg
import pytest

from rehearsal import cluster, plan, sample
from rehearsal.sqlguard import Refused


def titles(r):
    return {f["id"].rstrip(":"): f["title"] for f in r["findings"]}


def test_release_118_breaks_five_tables_and_the_task_shows_one(run):
    r = run()
    firms = [c[1] for c in sample.rows()["cases"]]
    small = [c for c in sample.rows()["cases"] if firms.count(c[1]) <= 10]
    closed = [c[0] for c in sample.rows()["cases"] if c[4] == "Open"][:4]
    untouched = [c for c in small if c[0] not in closed]  # a later change of a row carries the whole row
    assert titles(r) == {
        "old_rows:cases:repeat_employer": f"cases.repeat_employer is empty in {len(untouched)} old rows",
        "as_text:cases:repeat_employer": "cases.repeat_employer arrives as text",
        "suspended:back_wages": "back_wages stopped. 12 rows are out of date",  # 6 new and 6 paid
        "cut:case_notes:body": "case_notes.body is cut in 2 rows",
        "not_selected:payment_plans": "payment_plans never arrives. The source has 5 rows",  # 6 written, 1 deleted
        "no_key:case_handoffs": "case_handoffs loses 2 changes and 1 delete",
    }
    assert [f["seen"] for f in r["findings"] if f["level"] == "wrong"].count(True) == 1 == r["console"]["errored"]
    assert [s["state"] for s in r["statements"]] == ["wrong", "ok", "wrong", "wrong", "wrong", "wrong", "ok"]
    assert [x["state"] for x in r["reports"]] == ["same", "wrong", "wrong"]
    assert not r["ok"]


def test_reports_are_compared_with_figures_worked_out_by_hand(run):
    data = sample.rows()
    district = {c[0]: c[3] for c in data["cases"]}
    owed = {}
    for _, case, amount, paid in data["back_wages"]:
        if paid is None:
            owed[district[case]] = round(owed.get(district[case], 0) + float(amount), 2)
    r = {x["key"]: x for x in run()["reports"]}
    # The table stopped before the morning's work, so the report still shows last night.
    assert {x["name"]: x["reporting"] for x in r["back_wages_owed"]["rows"]} == owed
    signed = r["signed_agreements"]["rows"]
    assert sum(x["source"] for x in signed) - sum(x["reporting"] for x in signed) == 2


def test_first_fixes_make_the_release_pass(run, make, fixed):
    p = fixed(make(), run())
    again = run(**p.model_dump())
    assert again["ok"] and again["findings"] == [] and again["errors"] == []
    assert all(t["same"] for t in again["tables"]) and len(again["tables"]) == 7


def test_after_the_release_a_setting_alone_does_not_repair_old_notes(run, make, fixed):
    p = make(mode="after")
    first = run(mode="after")
    assert titles(first)["cut:case_notes:body"] == "case_notes.body is cut in 4 rows"
    half = run(**fixed(p, first, "Raise LobMaxSize only").model_dump())
    assert titles(half)["cut:case_notes:body"] == "case_notes.body is cut in 2 rows"
    whole = run(**fixed(p, first).model_dump())
    assert whole["ok"] and whole["findings"] == []
    assert {"table": "case_notes", "report": "Notes that end in a signed agreement"} in whole["empty"]


def test_reload_instead_of_fill_empties_a_report_meanwhile(run, make, fixed):
    first = run()
    r = run(**fixed(make(), first, "Reload cases").model_dump())
    assert "old_rows:cases:repeat_employer" not in titles(r)
    assert {"table": "cases", "report": "Open cases by district"} in r["empty"]


def test_dropped_columns_and_tables(run, make, fixed):
    for mode in ("before", "after"):
        p = make(mode=mode, release=sample.CLEANUP)
        r = run(**p.model_dump())
        assert [x["state"] for x in r["reports"]] == ["broken"] * 3
        assert set(titles(r)) == {"suspended:cases", "suspended:back_wages"}
        r = run(**fixed(p, r).model_dump())
        assert r["ok"] and [x["state"] for x in r["reports"]] == ["removed"] * 3


def test_quiet_release_passes(run):
    r = run(release=sample.QUIET)
    assert r["ok"] and r["findings"] == []


def test_a_release_that_fails_stops_there(run):
    r = run(release="CREATE TABLE a (id int PRIMARY KEY);\nALTER TABLE nothing ADD COLUMN x int;\nDROP TABLE a;")
    assert (r["failed"]["n"], r["failed"]["line"]) == (2, 2) and "does not exist" in r["failed"]["message"]


def test_json_cut_in_the_middle_is_refused_by_the_reporting_database(run, make, fixed):
    p = make(release="CREATE TABLE case_forms (form_id int PRIMARY KEY, answers jsonb NOT NULL);")
    r = run(**p.model_dump())
    assert "invalid input syntax for type json" in next(f["why"] for f in r["findings"] if f["kind"] == "row_error")
    assert run(**fixed(p, r).model_dump())["ok"]


def test_replica_identity_full_is_enough_without_a_key(run):
    make = "CREATE TABLE case_tags (case_id int NOT NULL, tag varchar(20) NOT NULL);"
    assert titles(run(release=make)) == {"no_key:case_tags": "case_tags loses 2 changes and 1 delete"}
    assert run(release=make + "ALTER TABLE case_tags REPLICA IDENTITY FULL;")["ok"]


def test_settings_are_followed(run, make):
    p = make()
    keep = run(release="DROP TABLE case_notes;", settings=p.settings.replace('"HandleSourceTableDropped": true',
                                                                             '"HandleSourceTableDropped": false'))
    assert "left:case_notes" in titles(keep)
    blind = run(release="ALTER TABLE cases ADD COLUMN note varchar(20);", endpoint=p.endpoint.replace(
        '"CaptureDdls": true', '"CaptureDdls": false'))
    assert "no_column:cases:note" in titles(blind)
    full = p.settings.replace('"FullLobMode": false', '"FullLobMode": true')
    assert "cut:case_notes:body" not in titles(run(settings=full))


def test_a_script_that_fails_on_the_reporting_side_is_named(run):
    r = run(release=sample.QUIET, after_sql="\nDROP VIEW nothing;", reload=["payment_plans"])
    assert [(e["file"], e["line"]) for e in r["errors"]] == [("Tables to reload", None), ("reporting-after.sql", 2)]
    assert not r["ok"]


def test_nothing_is_left_on_the_server(run):
    run()
    run(release="DROP TABLE nothing;")
    with cluster.connect() as c:
        assert c.execute("SELECT count(*) FROM pg_replication_slots WHERE slot_name LIKE 'rr_run%'").fetchone()[0] == 0
        assert c.execute("SELECT count(*) FROM pg_database WHERE datname LIKE 'rr_run%'").fetchone()[0] == 0


def test_the_release_runs_as_a_role_without_rights():
    with cluster.pair() as (src, _, _), cluster.connect(src, runner=True) as c:
        for q in ("SELECT pg_read_file('/etc/passwd')", "COPY cases TO PROGRAM 'id'", "DROP TABLE awsdms_ddl_audit",
                  "SET ROLE postgres", "CREATE DATABASE x", "DROP EVENT TRIGGER awsdms_intercept_ddl"):
            try:
                c.execute(q)
            except psycopg.Error as e:
                assert e.sqlstate in ("42501", "22023"), q  # no privilege, or no such role
            else:
                raise AssertionError(q)


def test_truncate_of_several_tables_reaches_each(run):
    r = run(release="TRUNCATE cases CASCADE;")
    assert r["ok"] and r["findings"] == [] and {t["name"]: t["reporting"] for t in r["tables"]}["cases"] == 6


def test_a_changed_key_is_ignored_as_the_guide_says(run, make, fixed):
    p = make(release="INSERT INTO employers VALUES (90, 'Northwind Bakery', 'Food service');\n"
                     "UPDATE employers SET employer_id = 91 WHERE employer_id = 90;")
    r = run(**p.model_dump())
    assert titles(r) == {"key_changed:employers": "employers keeps the old key of 1 row"}
    assert run(**fixed(p, r).model_dump())["ok"]


def test_fixes_quote_names_that_need_it(run, make, fixed):
    for mode in ("before", "after"):
        p = make(mode=mode, release='ALTER TABLE cases ADD COLUMN "Flag" boolean NOT NULL DEFAULT false;')
        again = run(**fixed(p, run(**p.model_dump())).model_dump())
        assert again["ok"] and again["errors"] == []
    r = run(release='CREATE TABLE "Case Files" (id int PRIMARY KEY);')
    assert [f["fixes"] for f in r["findings"]] == [[]]


def test_a_key_is_only_offered_where_it_can_be_added(run):
    r = run(release="ALTER TABLE cases DROP CONSTRAINT cases_pkey CASCADE;")
    lost = next(f for f in r["findings"] if f["kind"] == "no_key")
    assert lost["fixes"] == [] and lost["title"] == "cases loses 4 changes"


def test_a_refused_row_is_not_called_an_old_row(run):
    r = run(release="ALTER TABLE cases ADD COLUMN answers jsonb;")
    assert [f["kind"] for f in r["findings"]] == ["row_error"]


def test_a_table_that_was_made_anew_can_be_caught_up(run, make, fixed):
    p = make(mode="after", release="DROP TABLE case_notes; CREATE TABLE case_notes (note_id int PRIMARY KEY, body text);")
    r = run(**p.model_dump())
    assert "suspended:case_notes" in titles(r)
    assert "suspended:case_notes" not in titles(run(**fixed(p, r).model_dump()))


def test_a_table_of_defaults_gets_rows(run):
    r = run(release="CREATE TABLE case_s (id bigserial PRIMARY KEY, n int DEFAULT 4);")
    assert r["refused"] == [] and {t["name"]: t["source"] for t in r["tables"]}["case_s"] == 5


def test_a_file_that_grows_too_large_is_told_in_words(run, monkeypatch):
    error = type("Full", (psycopg.errors.InternalError_,), {"sqlstate": "XX000"})
    real = psycopg.Connection.execute

    def execute(self, query, *a, **k):
        if query == "DELETE FROM case_notes":
            raise error("could not extend file")
        return real(self, query, *a, **k)

    monkeypatch.setattr(psycopg.Connection, "execute", execute)
    with pytest.raises(Refused, match="too large"):
        run(release="DELETE FROM case_notes;")


def test_settings_that_are_not_rehearsed_are_named(run, make):
    assert run(release=sample.QUIET)["untested"] == []
    text = '{"TargetMetadata": {"LobMaxSize": 32, "InlineLobMaxSize": 8}, "ValidationSettings": {"EnableValidation": true}}'
    assert run(release=sample.QUIET, settings=text)["untested"] == [
        "TargetMetadata.InlineLobMaxSize", "ValidationSettings.EnableValidation"]


def test_the_runbook_only_has_commands_that_can_run(run, make, fixed):
    renamed = make(release="ALTER TABLE cases RENAME TO matters;")
    r = run(**renamed.model_dump())
    assert len(r["queries"]) == 3 and all("matters" in q for q in r["queries"])
    clean = make(release=sample.CLEANUP)
    clean = fixed(clean, run(**clean.model_dump()))
    assert run(**clean.model_dump())["queries"] == []
    assert "psql \"$db\"" not in plan.markdown(clean, [])


def test_the_way_back_works_before_the_release(run, make, fixed):
    p = fixed(make(), run())
    with zipfile.ZipFile(io.BytesIO(plan.bundle(p, []))) as z:
        back = z.read("way-back.sql").decode()
        assert "way-back.sql" in z.read("runbook.md").decode()
    with cluster.pair() as (_, rpt, _), cluster.connect(rpt, runner=True) as c:
        was = c.execute("SELECT * FROM back_wages_owed ORDER BY 1").fetchall()
        c.execute(p.before_sql)
        c.execute(back)
        assert c.execute("SELECT * FROM back_wages_owed ORDER BY 1").fetchall() == was
