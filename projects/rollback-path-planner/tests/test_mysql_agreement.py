"""Every verdict of the SQL reader must be the one a real MySQL 8.0 server gave."""
import json
from pathlib import Path

import pytest
import yaml

from rollbackpath.bundle import read, sample_files
from rollbackpath.plan import bridge
from rollbackpath.queries import check
from rollbackpath.schema import Schema, SqlError
from rollbackpath.sqltext import statements

HERE = Path(__file__).parent
CASES = yaml.safe_load((HERE / "mysql_cases.yaml").read_text())
RECORDED = json.loads((HERE / "mysql_recorded.json").read_text())


@pytest.mark.parametrize("i", range(len(CASES["statements"])))
def test_statement_gets_the_error_mysql_gave(i):
    case, real = CASES["statements"][i], RECORDED["statements"][i]
    assert case["sql"] == real["sql"], "run tests/record_mysql.py again"
    schema = Schema.read(CASES["schema"])
    errors = [p for p in check(statements(case["sql"])[0], schema, case.get("strict", True)) if p.level == "error"]
    first = (errors[0].code, errors[0].message) if errors else (0, "")
    assert first == (real["code"], real["message"]) and real["code"] == case["expect"]


@pytest.mark.parametrize("i", range(len(CASES["changes"])))
def test_schema_change_costs_what_mysql_says(i):
    case, real = CASES["changes"][i], RECORDED["changes"][i]
    assert case["sql"] == real["sql"], "run tests/record_mysql.py again"
    schema = Schema.read(CASES["schema"])
    try:
        got, message = schema.apply(statements(case["sql"])[0]).algorithm, ""
    except SqlError as e:
        got, message = e.code, e.message
    assert (got, message) == (real["result"], real["message"]) and got == case["expect"]


@pytest.mark.parametrize("version", ["previous", "current"])
@pytest.mark.parametrize("stage", ["before", "migrated", "repaired", "down"])
def test_sample_release_agrees_with_mysql(stage, version):
    files = sample_files()
    r = read(files)
    change = {"before": "", "migrated": files["db/migration.up.sql"],
              "repaired": files["db/migration.up.sql"] + bridge(r),
              "down": files["db/migration.up.sql"] + files["db/migration.down.sql"]}[stage]
    schema = Schema.read(files["db/schema.before.sql"] + change)
    for q, (code, message) in zip(getattr(r, version), RECORDED["release"][stage][version], strict=True):
        found = check(q.statement, schema)
        assert ((found[0].code, found[0].message) if found else (0, "")) == (code, message)


def test_mysql_refuses_the_down_migration_once_a_row_holds_the_new_value():
    assert RECORDED["release"]["down with an in_review row"][0] == 1265
