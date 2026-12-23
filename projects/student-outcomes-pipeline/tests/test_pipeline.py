from pathlib import Path

from streamlit.testing.v1 import AppTest

from outcomes import access, pipeline

APP = Path(__file__).resolve().parents[1] / "src" / "outcomes" / "app.py"


def test_clean_load_publishes_everything(manifest):
    run = pipeline.run("none", manifest)
    assert run.held == []
    assert set(run.checks.result) == {"passed"}
    assert set(pipeline.publish(run, {})) == set(pipeline.MARTS)


def test_late_attendance_holds_only_attendance(manifest):
    assert pipeline.run("attendance", manifest).held == ["mart_attendance"]


def test_renamed_column_holds_only_college(manifest):
    run = pipeline.run("schema", manifest)
    assert run.held == ["mart_college"]
    assert "FAILED" in set(run.checks.result)


def test_duplicate_rows_hold_every_dashboard(manifest):
    run = pipeline.run("duplicates", manifest)
    assert sorted(run.held) == sorted(pipeline.MARTS)
    assert run.checks[run.checks.check.str.startswith("unique_stg_enrollments")].result.tolist() == ["FAILED"]


def test_held_dashboard_keeps_last_good_numbers(manifest):
    good = pipeline.publish(pipeline.run("none", manifest), {})
    after = pipeline.publish(pipeline.run("attendance", manifest), good)
    assert after["mart_attendance"] is good["mart_attendance"]


def test_ambiguous_match_goes_to_review(manifest):
    con = pipeline.run("none", manifest).con
    review = con.execute("select count(*), count(student_id) from int_clearinghouse_match "
                         "where match_status = 'needs review'").fetchone()
    assert review[0] >= 3 and review[1] == 0


def test_ai_assistant_gets_no_student_list(manifest):
    con = pipeline.run("none", manifest).con
    answer = access.student_list(con, "AI assistant", "Applied AI")
    assert not answer.allowed and answer.rows is None


def test_list_hides_birth_date_and_opted_out(manifest):
    con = pipeline.run("none", manifest).con
    answer = access.student_list(con, "Instructor", "Applied AI")
    assert list(answer.rows.columns) == ["first_name", "last_name", "university", "status"]
    total = con.execute("select count(*) from fct_enrollment where course = 'Applied AI'").fetchone()[0]
    assert len(answer.rows) < total


def test_small_groups_are_hidden(manifest):
    con = pipeline.run("none", manifest).con
    rows = access.counts(con, "AI assistant", ["university", "course", "term"]).rows
    assert rows.students.isna().any()
    assert (rows.students.dropna() >= access.SMALL_GROUP).all()


def test_unknown_grouping_is_refused(manifest):
    con = pipeline.run("none", manifest).con
    assert not access.counts(con, "Program lead", ["email"]).allowed


def test_app_walk(manifest):
    at = AppTest.from_file(str(APP), default_timeout=60).run()
    assert not at.exception
    assert "Attendance and completion" in at.error[0].value
    at.selectbox[0].set_value("none")
    at.button[0].click().run()
    assert at.success[0].value == "All four dashboards published."
