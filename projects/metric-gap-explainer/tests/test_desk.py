import io
import re
import time
import zipfile

import pytest
import yaml
from fastapi.testclient import TestClient

from metricgap import main
from metricgap.__main__ import main as command
from metricgap.bridge import explain
from metricgap.desk import Desk
from metricgap.sqlmodel import Unsupported

GOOD = {"join.coverage.on": "engagement", "spend.where.status": "scorecard", "join.spend.kind": "scorecard",
        "spend.where.period": "scorecard", "funded.where.wallet": "scorecard"}


@pytest.fixture(scope="module")
def desk():
    return Desk()


@pytest.fixture(scope="module")
def web():
    return TestClient(main.app)


def notices(desk, answers=GOOD):
    return [p["plan"] for p in desk.view(answers)["impact"] if p["notice"]]


def gate(view, key):
    return next(g for g in view["gates"] if g["key"] == key)


def test_every_difference_between_the_sample_reports_has_a_question(desk):
    assert {q["key"] for q in desk.view({})["questions"]} == set(GOOD)
    assert desk.unasked == []


def test_the_sample_opens_with_two_open_questions_and_no_definition(desk):
    view = desk.view(desk.settled)
    assert [q["key"] for q in view["questions"] if q["answer"] is None] == ["join.coverage.on", "spend.where.status"]
    assert view["definition"] is None
    assert gate(view, "answered")["ok"] is False
    # Independent of the parser: the scorecard's own file, run as it is written.
    plain = desk.engine.rows(re.sub(r"SELECT c\.plan_id,", "SELECT", desk.sql["scorecard"]).replace("GROUP BY c.plan_id", ""))
    assert view["reports"][0]["value"] == pytest.approx(plain[0][0])


def test_an_answer_that_counts_members_twice_cannot_pass(desk):
    view = desk.view({**GOOD, "join.coverage.on": "scorecard"})
    switched = desk.engine.rows("SELECT count(*) FROM (SELECT member_id FROM silver.coverage GROUP BY 1 HAVING count(*) > 1)")[0][0]
    assert gate(view, "repeats")["ok"] is False
    assert f"{switched} rows" in gate(view, "repeats")["text"]


def test_every_report_is_explained_down_to_the_last_point(desk):
    for left in [*desk.sql]:
        for right in [*desk.sql, "definition"]:
            b = desk.compare(left, right, GOOD)
            assert round(b["start"] + sum(s["points"] for s in b["steps"]), 2) == pytest.approx(b["end"]), (left, right)


def test_plans_whose_number_moves_need_a_notice_and_one_falls_below_its_guarantee(desk):
    view = desk.view(GOOD)
    below = [p for p in view["impact"] if p["falls_below"]]
    assert [p["plan"] for p in below] == ["BRK"]
    assert below[0]["before"] >= below[0]["guaranteed"] > below[0]["after"]
    for p in view["impact"]:
        assert p["notice"] == (abs(p["after"] - p["before"]) >= 1.0 or p["falls_below"])
        if p["notice"]:
            assert f"{p['after']:.1f}%" in p["text"] and f"{p['before']:.1f}%" in p["text"]
    assert gate(view, "notices")["ok"] is False
    assert all(g["ok"] for g in desk.view(GOOD, notices(desk))["gates"])


def test_changing_an_answer_changes_the_number_and_the_plans_to_tell(desk):
    strict, loose = desk.view(GOOD), desk.view({**GOOD, "spend.where.status": "engagement"})
    assert loose["definition"]["value"] > strict["definition"]["value"]
    assert notices(desk) != notices(desk, {**GOOD, "spend.where.status": "engagement"})


def test_the_project_is_refused_until_every_check_passes(web, desk):
    refused = web.post("/api/project", json={"answers": GOOD, "notices": []})
    assert refused.status_code == 409 and "notice" in refused.json()["detail"]
    built = web.post("/api/project", json={"answers": GOOD, "notices": notices(desk)})
    assert built.status_code == 200
    assert all(t["ok"] for t in built.json()["tests"])


def test_the_download_is_private_and_holds_the_files_shown(web, desk):
    body = {"answers": GOOD, "notices": notices(desk)}
    shown = {f["path"]: f["text"] for f in web.post("/api/project", json=body).json()["files"]}
    answer = web.post("/api/project/download", json=body)
    assert answer.headers["cache-control"] == "private, no-store"
    with zipfile.ZipFile(io.BytesIO(answer.content)) as z:
        assert {n.split("/", 1)[1]: z.read(n).decode() for n in z.namelist()} == shown
    for path, text in shown.items():
        if path.endswith(".yml"):
            assert yaml.safe_load(text)


def test_a_new_report_that_redefines_the_metric_is_caught_and_priced(web, desk):
    sample = web.get("/api/desk").json()["check_sample"]
    r = web.post("/api/check", json={"sql": sample, "answers": GOOD}).json()
    assert r["same"] is False
    assert r["bridge"]["steps"]
    same = web.post("/api/check", json={"sql": desk.view(GOOD)["definition"]["sql"], "answers": GOOD}).json()
    assert same["same"] is True


def test_wrong_input_gets_a_reason_and_never_a_stack_trace(web):
    assert web.post("/api/check", json={"sql": "drop table x", "answers": GOOD}).status_code == 422
    assert web.post("/api/check", json={"sql": "SELECT", "answers": {}}).status_code == 422
    assert web.post("/api/desk", json={"answers": {"nope": "scorecard"}}).status_code == 422
    assert web.post("/api/desk", json={"answers": {"spend.where.status": "nobody"}}).status_code == 422
    assert web.post("/api/desk", json={"answers": GOOD, "left": "x"}).status_code == 422
    assert web.post("/api/desk", json={"answers": 5}).status_code == 422
    assert web.post("/api/desk", json={"answers": {}, "right": "definition"}).status_code == 422
    assert web.get("/health").json() == {"status": "ok"}


def test_files_outside_the_sample_cannot_be_read(web):
    for sql in ("SELECT plan_id, count(*) AS v FROM read_text('/etc/passwd') GROUP BY 1",
                "SELECT plan_id, count(*) AS v FROM '/etc/passwd' GROUP BY 1",
                "SELECT plan_id, max(getenv('PATH')) AS v FROM silver.coverage GROUP BY 1",
                "SELECT plan_id, count(*) AS v FROM information_schema.tables GROUP BY 1"):
        assert web.post("/api/check", json={"sql": sql, "answers": GOOD}).status_code == 422


def test_the_command_fails_a_build_when_a_report_redefines_the_metric(desk, tmp_path, capsys):
    definition = tmp_path / "definition.sql"
    definition.write_text(desk.view(GOOD)["definition"]["sql"])
    report = tmp_path / "report.sql"
    report.write_text(desk.sql["engagement"])
    assert command([str(report), str(definition)]) == 1
    assert "definition 40.08%, report 59.00%" in capsys.readouterr().out
    assert command([str(definition), str(definition)]) == 0
    assert command([str(report), "missing.sql"]) == 2


def test_a_comparison_has_one_time_limit_for_all_its_mixtures(desk):
    with pytest.raises(Unsupported, match="longer than 0 seconds"):
        explain(desk.reports["scorecard"], desk.reports["engagement"], desk.engine, seconds=0)


@pytest.mark.parametrize("old, new", [
    ("silver.allowances AS allowances", "silver.allowances AS allowances TABLESAMPLE 10%"),
    ("funded AS (", "funded(member_id, funded) AS ("),
    ("silver.coverage AS coverage", "silver.coverage AS coverage(member_id, plan_id, tier, end_date, start_date)"),
    ("100.0 *", "100.0 * (1 + random() / 10) *"),
])
def test_a_query_the_desk_reads_differently_than_it_runs_is_never_called_the_same(web, desk, old, new):
    sql = desk.view(GOOD)["definition"]["sql"]
    assert old in sql
    answer = web.post("/api/check", json={"sql": sql.replace(old, new), "answers": GOOD})
    assert answer.status_code == 200 and new.startswith("funded(") or answer.status_code == 422, answer.json()


def test_a_query_may_leave_out_the_schema_name(web, desk):
    sql = desk.view(GOOD)["definition"]["sql"].replace("silver.", "")
    assert web.post("/api/check", json={"sql": sql, "answers": GOOD}).json()["same"] is True


def test_the_explained_check_fails_when_a_report_was_read_wrongly():
    own = Desk()
    assert gate(own.view(GOOD), "explained")["ok"] is True
    own.reports["finance"] = own.reports["renewal"]
    assert gate(own.view(GOOD), "explained")["ok"] is False


def test_each_definition_that_passes_the_checks_gives_a_project_whose_tests_pass(desk):
    built = 0
    for status in ("scorecard", "engagement"):
        for buyers in ("scorecard", "engagement"):
            for period in ("scorecard", "finance"):
                for wallets in ("scorecard", "renewal"):
                    answers = {**GOOD, "spend.where.status": status, "join.spend.kind": buyers,
                               "spend.where.period": period, "funded.where.wallet": wallets}
                    project = desk.project(answers, notices(desk, answers))
                    assert all(t["ok"] for t in project["tests"]), (answers, project["tests"])
                    built += 1
    assert built == 16


def test_one_check_ends_within_its_time_limit_even_when_each_query_is_slow(desk, monkeypatch):
    monkeypatch.setattr("metricgap.desk.SECONDS", 1.0)
    sql = """SELECT c.plan_id, count(*) AS v FROM silver.coverage c JOIN silver.allowances a ON 1 = 1
             JOIN silver.card_purchases p ON p.amount > a.funded - 1000 GROUP BY c.plan_id"""
    start = time.monotonic()
    with pytest.raises(Unsupported, match="seconds"):
        desk.check(sql, GOOD)
    assert time.monotonic() - start < 3


def test_another_way_to_write_the_same_number_is_not_called_a_new_definition(web, desk):
    sql = desk.view(GOOD)["definition"]["sql"]
    other = sql.replace("100.0 * sum(spend.spent)", "sum(spend.spent) * 100")
    assert other != sql
    answer = web.post("/api/check", json={"sql": other, "answers": GOOD}).json()
    assert (answer["same"], answer["same_numbers"]) == (False, True)
    assert web.post("/api/check", json={"sql": desk.sql["engagement"], "answers": GOOD}).json()["same_numbers"] is False


def test_the_numbers_in_the_readme(web, desk):
    opened = desk.compare("scorecard", "engagement", {})
    assert (opened["start"], opened["end"], [s["points"] for s in opened["steps"]]) == (41.95, 59.0, [13.87, 4.67, -1.49])
    assert [r["repeats"] for r in desk.view({})["reports"]] == [236, 0, 0, 0]
    assert len(notices(desk)) == 3
    sample = web.post("/api/check", json={"sql": web.get("/api/desk").json()["check_sample"], "answers": GOOD}).json()
    assert [s["points"] for s in sample["bridge"]["steps"]] == [4.02, 1.96]


def test_no_pasted_query_stays_in_memory(web):
    sql = "SELECT plan_id, count(*) AS v FROM silver.coverage WHERE tier <> 'my secret' GROUP BY plan_id"
    assert web.post("/api/check", json={"sql": sql, "answers": GOOD}).status_code == 200
    assert "my secret" not in f"{main.desk.engine.cache} {main.desk.engine.repeated}"
