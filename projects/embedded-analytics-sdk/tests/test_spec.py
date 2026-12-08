import pytest

from embedded_analytics.engine import db
from embedded_analytics.spec import Spec, SpecError, compile_sql, render, validate


def test_validate_accepts_a_full_spec():
    s = validate({"metric": "count", "group_by": "rail", "filters": {"status": "failed"},
                  "days": 30, "order": "desc", "limit": 3})
    assert s.filters == {"status": "failed"}


@pytest.mark.parametrize("raw", [
    {"metric": "count; DROP TABLE transfers"},
    {"metric": "count", "group_by": "tenant_id"},
    {"metric": "count", "filters": {"tenant_id": "t_brightwire"}},
    {"metric": "count", "filters": {"rail": "x' OR '1'='1"}},
    {"metric": "count", "tenant": "t_brightwire"},
    {"metric": "count", "days": 0},
    {"metric": "count", "days": True},
    {"metric": "count", "limit": 500},
    {"metric": "count", "order": "sideways"},
    "count",
    None,
])
def test_validate_rejects(raw):
    with pytest.raises(SpecError):
        validate(raw)


def test_every_compiled_query_is_tenant_scoped_and_parameterised():
    sql, params = compile_sql(Spec("volume", "week", {"rail": "ach"}, 30), "t_halcyon")
    assert "tenant_id = ?" in sql
    assert params[0] == "t_halcyon"
    assert "ach" not in sql and "t_halcyon" not in sql
    assert "t_halcyon" in render(sql, params)


def test_authorizer_blocks_writes_and_other_tables():
    for bad in ("DELETE FROM transfers", "DROP TABLE transfers", "UPDATE transfers SET fee=0",
                "SELECT name FROM sqlite_master"):
        with pytest.raises(Exception, match="authoriz|prohibited"):
            db().execute(bad)
