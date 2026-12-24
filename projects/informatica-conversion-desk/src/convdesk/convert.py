"""Write Snowflake SQL and a pipeline outline for a parsed mapping."""
import re

from . import expr
from .data import LOOKUPS, TEXT
from .mapping import Mapping

RULES = {
    "null-concat": ("NULL inside ||", "Informatica skips a NULL in a concatenation. Snowflake returns NULL for the whole value.",
                    ["staging", "upsert"]),
    "lookup-first": ("Lookup with several matches", "The lookup returns one row. A plain join returns every match and multiplies rows.",
                     ["lookup", "upsert"]),
    "iif-default": ("IIF with no else value", "Informatica fills 0 or an empty string. A CASE with no ELSE gives NULL.",
                    ["rollup"]),
    "last-row": ("Aggregator with no aggregate", "Informatica keeps the last row of each group. GROUP BY with ANY_VALUE picks any row.",
                 ["latest"]),
}
AGG = re.compile(r"(COUNT|SUM|AVG|MIN|MAX)\((\w+)\)")
ALLOWED = {"REPLACE", "REGEXP_REPLACE", "TRANSLATE", "UPPER", "LOWER", "TRIM", "LTRIM", "RTRIM", "COALESCE",
           "NULLIF", "SUBSTR", "LPAD", "CASE", "WHEN", "THEN", "ELSE", "END", "IS", "NOT", "NULL", "AND", "OR"}
PART = re.compile(r"\s*(?:'(?:[^']|'')*'|\d+|[A-Za-z_]\w*|\|\||<>|>=|<=|[=<>+\-*/(),])")


def check_draft(text: str, columns: list) -> str:
    """A typed or model-written expression is run, so only listed words get through."""
    text = text.strip().rstrip(";").strip()
    if not text or len(text) > 300:
        raise ValueError("write one SQL expression of up to 300 characters")
    pos = 0
    while pos < len(text):
        m = PART.match(text, pos)
        if not m:
            raise ValueError(f"not allowed in an expression: {text[pos:pos + 12]}")
        word = m.group().strip()
        if re.match(r"[A-Za-z_]", word) and word.upper() not in ALLOWED and word.upper() not in columns:
            raise ValueError(f"{word} is not a source column or an allowed function")
        pos = m.end()
    return text


def convert(m: Mapping, rules: set, drafts: dict) -> dict:
    """Returns the SELECT, the Snowflake statement, the outline and the ports still waiting for a draft."""
    cols = {c: f"s.{c}" for c in m.columns}
    outline = [("Table Input", m.source)]
    ctes, current, open_ports, where, order_keys = [], m.source, [], [], []
    select = None
    for n, (kind, cfg) in enumerate(m.steps, 1):
        if kind == "Lookup Procedure":
            table, on = cfg["table"], cfg["on"]
            returns = cfg["returns"].split(",")
            if table not in LOOKUPS or on not in cols:
                raise ValueError(f"the demo has no lookup table or key named {table} / {on}")
            key = LOOKUPS[table]["key"]
            ref = table
            if "lookup-first" in rules:
                ref = (f"(SELECT * FROM {table} QUALIFY ROW_NUMBER() OVER "
                       f"(PARTITION BY {key} ORDER BY {cfg['order']}) = 1)")
            alias = f"l{n}"
            picked = ", ".join(f"{alias}.{r}" for r in returns)
            ctes.append(f"t{n} AS (\n  SELECT s.*, {picked}\n  FROM {current} s\n  LEFT JOIN {ref} {alias}\n"
                        f"    ON s.{on} = {alias}.{key}\n)")
            current = f"t{n}"
            cols.update({r: f"s.{r}" for r in returns})
            outline.append(("Join (left)", f"{table} on {on}" + (", one row per key" if "lookup-first" in rules else "")))
        elif kind == "Filter":
            condition = expr.sql(expr.parse(cfg["condition"]), cols, TEXT, rules)
            where.append(condition)
            outline.append(("Filter", cfg["condition"]))
        elif kind == "Sorter":
            order_keys = cfg["keys"].split(",")
        elif kind == "Aggregator":
            group = cfg["group"].split(",")
            if not set(group) <= set(cols):
                raise ValueError("group-by field is not available")
            picks = [cols[g] for g in group]
            aggregated = [AGG.fullmatch(t) for _, t in cfg["ports"]]
            if all(aggregated):
                for (port, _), a in zip(cfg["ports"], aggregated):
                    picks.append(f"{a[1]}({cols[a[2]]}) AS {port}")
                select = _select(picks, current, where) + "\nGROUP BY " + ", ".join(cols[g] for g in group)
                outline.append(("Aggregate", "by " + cfg["group"]))
            elif "last-row" in rules:
                picks += [f"{cols[t]} AS {port}" for port, t in cfg["ports"]]
                keys = [k for k in order_keys if k not in group]
                if not keys:
                    raise ValueError("last-row needs the Sorter's order")
                by = ", ".join(f"{cols[k]} DESC" for k in keys)
                select = (_select(picks, current, where) + "\nQUALIFY ROW_NUMBER() OVER (PARTITION BY "
                          + ", ".join(cols[g] for g in group) + f" ORDER BY {by}) = 1")
                outline.append(("Rank and Filter", f"last row by {', '.join(keys)}"))
            else:
                picks += [f"ANY_VALUE({cols[t]}) AS {port}" for port, t in cfg["ports"]]
                select = _select(picks, current, where) + "\nGROUP BY " + ", ".join(cols[g] for g in group)
                outline.append(("Aggregate", "by " + cfg["group"] + " (any value)"))
            where = []
        elif kind in ("Expression", "Update Strategy"):
            picks = []
            for port, text in cfg["ports"]:
                if port in drafts:
                    sql = check_draft(drafts[port], m.columns)
                    for c in sorted(m.columns, key=len, reverse=True):
                        sql = re.sub(rf"(?<!['\w.]){c}(?!['\w])", f"s.{c}", sql, flags=re.IGNORECASE)
                else:
                    try:
                        node = expr.parse(text)
                        missing = expr.columns(node) - set(cols)
                        if missing:
                            raise ValueError(f"{port} reads unknown field(s): {', '.join(sorted(missing))}")
                        sql = expr.sql(node, cols, TEXT, rules)
                    except expr.Unsupported as ex:
                        open_ports.append({"port": port, "informatica": text, "why": str(ex)})
                        sql = "NULL"
                picks.append(f"{sql} AS {port}")
            ctes.append(f"t{n} AS (\n  " + _select(picks, current, where).replace("\n", "\n  ") + "\n)")
            current, where = f"t{n}", []
            cols = {port: f"s.{port}" for port, _ in cfg["ports"]}
            outline.append(("Calculator", f"{len(cfg['ports'])} columns"))
        else:
            raise ValueError(f"{kind} has no pattern; convert this mapping by hand")
    if select is None:
        select = _select(["*"], current, where)
    if ctes:
        select = "WITH " + ",\n".join(ctes) + "\n" + select
    if m.pattern == "upsert":
        statement = (f"MERGE INTO {m.target} t\nUSING (\n{select}\n) s\nON t.ID = s.ID\n"
                     "WHEN MATCHED AND s.ACTION = 'UPDATE' THEN UPDATE SET CITY = s.CITY, STATE = s.STATE\n"
                     "WHEN NOT MATCHED THEN INSERT (ID, CITY, STATE) VALUES (s.ID, s.CITY, s.STATE);")
        outline.append(("Table Update", f"{m.target}, insert or update"))
    else:
        statement = (f"CREATE OR REPLACE DYNAMIC TABLE {m.target}\n  TARGET_LAG = '1 hour'\n"
                     f"  WAREHOUSE = MIGRATION_WH\nAS\n{select};")
        outline.append(("Table Output", m.target))
    return {"select": select, "statement": statement, "outline": [{"component": a, "detail": b} for a, b in outline],
            "open_ports": open_ports}


def _select(picks: list, source: str, where: list) -> str:
    out = f"SELECT {', '.join(picks)}\nFROM {source} s"
    return out + ("\nWHERE " + " AND ".join(where) if where else "")
