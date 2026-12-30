"""Only one read-only SELECT over the three tables, with known functions, reaches DuckDB."""
import sqlglot
from sqlglot import exp
from sqlglot.errors import SqlglotError

FUNCTIONS = {
    "abs", "and", "anyvalue", "approxdistinct", "arraysize", "avg", "case", "cast", "ceil", "coalesce", "concat", "concatws", "count", "countif", "currentdate",
    "date", "dateadd", "datediff", "datesub", "datetrunc", "day", "dayofweek", "denserank", "exists", "extract", "firstvalue", "floor", "greatest", "if", "lag",
    "lastvalue", "lead", "least", "length", "lower", "max", "median", "min", "month", "nullif", "ntile", "or", "quantile", "rank", "round", "rownumber", "strtodate",
    "substring", "sum", "timestamptrunc", "timetostr", "trim", "trycast", "tsordstodate", "upper", "week", "xor", "year",
}
MAX_CHARS = 3000


class Refused(ValueError):
    pass


def parse(sql: str, tables: set[str]) -> exp.Query:
    if not sql.strip() or len(sql) > MAX_CHARS:
        raise Refused(f"Write one SELECT of at most {MAX_CHARS} characters.")
    try:
        trees = [t for t in sqlglot.parse(sql, read="duckdb") if t is not None]
    except SqlglotError as e:
        raise Refused("The query does not parse: " + str(e).split("\n")[0][:200]) from None
    if len(trees) != 1 or not isinstance(trees[0], exp.Query):
        raise Refused("Only one SELECT statement runs here.")
    tree = trees[0]
    ctes = {c.alias_or_name.lower() for c in tree.find_all(exp.CTE)}
    if any(w.args.get("recursive") for w in tree.find_all(exp.With)):
        raise Refused("Recursive queries are switched off here.")
    for node in tree.walk():
        if isinstance(node, exp.DML | exp.DDL | exp.Command | exp.Unnest | exp.Lateral | exp.Into) and not isinstance(node, exp.Query):
            raise Refused("Only plain SELECT runs here.")
        if isinstance(node, exp.Table) and (not isinstance(node.this, exp.Identifier) or node.args.get("db") or node.args.get("catalog") or node.name.lower() not in tables | ctes):
            raise Refused(f"Unknown table. The tables are {', '.join(sorted(tables))}.")
        if isinstance(node, exp.Func):
            name = (node.name if isinstance(node, exp.Anonymous) else node.key).lower().replace("_", "")
            if name not in FUNCTIONS:
                raise Refused(f"The function {name} is switched off here.")
    return tree


def canonical(tree: exp.Query) -> str:
    # What was checked is what runs: DuckDB never sees the visitor's own text.
    return tree.sql(dialect="duckdb", comments=False)
