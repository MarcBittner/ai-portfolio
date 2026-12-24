import pytest

from rehearsal import sample
from rehearsal.decode import UNCHANGED, parse
from rehearsal.files import Endpoint, Mappings, Settings, read
from rehearsal.sqlguard import RELEASE, REPORTING, Refused, split


def test_decode_lines_as_postgres_writes_them():
    c = parse("table public.cases: INSERT: id[integer]:7 name[character varying]:'O''Hara: x' "
              "at[timestamp without time zone]:null")
    assert (c.table, c.kind, c.new) == ("cases", "INSERT", {"id": "7", "name": "O'Hara: x", "at": None})
    c = parse("table public.\"Odd name\": UPDATE: old-key: id[integer]:1 new-tuple: id[integer]:2 tags[text[]]:'{a}'"
              " body[text]:unchanged-toast-datum")
    assert (c.table, c.old, c.new["id"], c.new["tags"], c.new["body"]) == ("Odd name", {"id": "1"}, "2", "{a}", UNCHANGED)
    c = parse("table public.x: DELETE: (no-tuple-data)")
    assert (c.kind, c.old) == ("DELETE", {})
    assert parse("table public.x: TRUNCATE: (no-flags)").kind == "TRUNCATE"
    several = parse('table public.a, public."B, c": TRUNCATE: cascade')
    assert (several.table, several.more, several.kind) == ("a", ["B, c"], "TRUNCATE")
    assert parse("BEGIN") is None and parse("table other.x: DELETE: id[integer]:1") is None


def test_mappings_percent_underscore_and_exclude():
    m = read(Mappings, sample.MAPPINGS, "m")
    assert [m.selects(t) for t in ("cases", "case_handoffs", "payment_plans", "back_wages")] == [True, True, False, True]
    rule = sample._include(1, "a[_]b")
    exact = Mappings.model_validate({"rules": [rule]})
    assert exact.selects("a_b") and not exact.selects("axb")
    assert Mappings.model_validate({"rules": [sample._include(1, "a_b")]}).selects("axb")
    stop = sample._include(2, "case_notes") | {"rule-action": "exclude"}
    assert not Mappings.model_validate({"rules": [sample._include(1, "%"), stop]}).selects("case_notes")


@pytest.mark.parametrize(("model", "text", "words"), [
    (Mappings, "{", "line 1: this is not valid JSON"),
    (Mappings, '{"rules": [{"rule-type": "table-settings"}]}', "does not model"),
    (Settings, '{"TargetMetadata": {"LobMaxSize": 0}}', "LobMaxSize"),
    (Endpoint, '{"PluginName": "pglogical"}', "PluginName"),
    (Endpoint, "[" * 5000, "not valid JSON"),
])
def test_files_that_cannot_be_used_name_the_place(model, text, words):
    with pytest.raises(Refused, match=words):
        read(model, text, "file.json")


def test_split_keeps_lines_and_ignores_semicolons_in_text():
    got = split("-- first; not a statement\nINSERT INTO a VALUES ('x;y');\n\nDROP TABLE a", RELEASE, "f")
    assert [(s.n, s.line, s.sql) for s in got] == [(1, 2, "INSERT INTO a VALUES ('x;y')"), (2, 4, "DROP TABLE a")]


@pytest.mark.parametrize("text", [
    "SELECT 1", "DO 'x'", "COPY cases TO PROGRAM 'id'", "SET ROLE postgres", "RESET ROLE", "GRANT ALL ON cases TO public",
    "CREATE FUNCTION f() RETURNS int LANGUAGE sql AS 'SELECT 1'", "CREATE VIEW v AS SELECT 1",
    "UPDATE cases SET status = pg_sleep(9)", "UPDATE cases SET status = set_config('role', 'postgres', false)",
    "UPDATE cases SET status = repeat('x', 900000000)", 'UPDATE cases SET status = "pg_sleep"(9)',
    "UPDATE cases SET status = pg_catalog.pg_sleep(9)", "INSERT INTO cases SELECT generate_series(1, 9)",
    "UPDATE cases SET status = U&'x'", "ALTER TABLE cases OWNER TO postgres", "DELETE FROM awsdms_ddl_audit",
    "UPDATE cases SET status = a.b(1)", "CREATE TABLE t (a int) PARTITION BY RANGE (a)", "UPDATE cases SET status = $$x$$",
    "UPDATE cases SET status = 'x", "CREATE TEMP TABLE t (a int)", "UPDATE cases SET status = 'a'; ; ;SELECT 1",
])
def test_sql_that_is_not_run(text):
    with pytest.raises(Refused):
        split(text, RELEASE, "release.sql")


def test_the_samples_and_a_view_are_let_through():
    for _, release in sample.SAMPLES:
        assert split(release, RELEASE, "release.sql")
    assert split("CREATE VIEW v AS SELECT district, count(*) FROM cases GROUP BY district", REPORTING, "after")


def test_thirty_statements_and_no_more():
    assert len(split("DELETE FROM cases;" * 30, RELEASE, "f")) == 30
    with pytest.raises(Refused, match="31 statements"):
        split("DELETE FROM cases;" * 31, RELEASE, "f")
