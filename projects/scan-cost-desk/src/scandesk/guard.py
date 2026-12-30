"""A visitor's SQL is read, never run: it has to be one SELECT over the three tables."""
import sqlglot
from sqlglot import exp
from sqlglot.errors import SqlglotError

MAX_CHARS = 3000


class Refused(ValueError):
    pass


def parse(sql: str, tables: set[str]) -> exp.Query:
    if not sql.strip() or len(sql) > MAX_CHARS:
        raise Refused(f"Write one SELECT of at most {MAX_CHARS} characters.")
    try:
        trees = [t for t in sqlglot.parse(sql, read="duckdb") if t is not None]
    except (SqlglotError, RecursionError) as e:
        raise Refused("The query does not parse: " + str(e).split("\n")[0][:200]) from None
    if len(trees) != 1 or not isinstance(trees[0], exp.Query):
        raise Refused("Only one SELECT statement is read here.")
    tree = trees[0]
    ctes = {c.alias_or_name.lower() for c in tree.find_all(exp.CTE)}
    for table in tree.find_all(exp.Table):
        if not isinstance(table.this, exp.Identifier) or table.args.get("db") or table.args.get("catalog") or table.name.lower() not in tables | ctes:
            raise Refused(f"Unknown table. The tables are {', '.join(sorted(tables))}.")
    return tree
