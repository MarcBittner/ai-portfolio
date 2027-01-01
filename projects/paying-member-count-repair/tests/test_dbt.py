"""dbt itself builds the project, runs its data tests and unit tests, and compiles what the page runs."""

import json

import pytest

from memberdesk import compile_sql, generate, warehouse


@pytest.fixture(scope="module")
def project(tmp_path_factory):
    folder = tmp_path_factory.mktemp("dbt")
    database = folder / "warehouse.duckdb"
    compile_sql.dev_database(database, generate.Params(visitors=600, november_visitors=120))
    return folder, database


def statuses(folder, database, *extra):
    compile_sql.dbt(["build", *extra], folder, database)
    results = json.loads((folder / "target" / "run_results.json").read_text())["results"]
    return {r["unique_id"].split(".", 2)[2]: r["status"] for r in results}


def test_dbt_build_passes_with_its_unit_tests(project):
    results = statuses(*project)
    assert all(s in ("success", "pass") for s in results.values()), results
    for trap in ("membership_and_a_document", "refunded_next_day", "half_past_eleven", "refused_then_accepted",
                 "left_and_came_back", "reported_twice", "one_cause_in_a_fixed_order"):
        assert any(trap in name for name in results), trap


def test_the_build_fails_when_a_topic_or_address_gets_through(project):
    results = statuses(*project, "--vars", "{replace_page_topics: false}")
    assert [s for name, s in results.items() if "no_topic_or_address_for_analysts" in name] == ["fail"]


def test_the_committed_sql_is_what_dbt_compiles(tmp_path):
    fresh = compile_sql.compiled(tmp_path)
    committed = {p.name: p.read_text() for p in (warehouse.DBT / "compiled").iterdir()}
    assert committed == fresh, "run: python -m memberdesk.compile_sql"
