"""The questions stand in .sql files and keep to what Oracle reads too. Parsing is not running:
nothing here has met an Oracle Database."""

import pytest
import sqlglot

from paymove.sqlrun import SQL

FILES = sorted(SQL.glob("*.sql"))


def test_there_are_sql_files():
    assert len(FILES) >= 9


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.name)
def test_parses_as_oracle(path):
    text = path.read_text().replace("ROW_TEXT_HERE", "COALESCE(CAST(A AS VARCHAR2(4000)), '~') || '|'")
    assert sqlglot.parse(text, read="oracle")
