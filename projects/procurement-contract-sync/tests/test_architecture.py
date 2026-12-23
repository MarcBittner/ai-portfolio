"""The rules in docs/adr, checked by the build instead of by review."""

import ast
from pathlib import Path

import pytest

from procsync import db, seed
from procsync.connectors.mapping import SOURCES, translate

SRC = Path(__file__).parents[1] / "src" / "procsync"


def imports(path: Path) -> set[str]:
    found = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            found |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            found.add("." * node.level + (node.module or ""))
    return found


def test_connectors_cannot_reach_the_database_or_the_pipeline():
    allowed = {"decimal", "pydantic", ".canonical"}
    for path in (SRC / "connectors").glob("*.py"):
        assert imports(path) <= allowed, path.name


@pytest.mark.parametrize("tid", seed.TENANTS)
def test_every_connector_meets_the_contract_for_every_customer(tid):
    covered = set()
    for sample in seed.samples(tid):
        translate(sample["source"], sample["payload"], seed.TENANTS[tid]["overrides"])
        covered.add(sample["source"])
    assert covered == set(SOURCES)


def test_every_table_with_customer_rows_has_row_security():
    db.migrate()
    with db.connect() as c:
        rows = c.execute(
            "SELECT c.relname FROM pg_class c JOIN pg_attribute a ON a.attrelid = c.oid AND a.attname = 'tenant_id' "
            "WHERE c.relkind = 'r' AND NOT c.relrowsecurity").fetchall()
    assert rows == []
