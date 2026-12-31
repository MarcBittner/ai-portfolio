"""Read the T-SQL with sqlglot: what converts, what needs a person, what depends on what."""
import logging
import re
from pathlib import Path

import sqlglot
from sqlglot import exp
from sqlglot.tokens import TokenType

logging.getLogger("sqlglot").setLevel(logging.CRITICAL)

SQL_FILE = Path(__file__).with_name("warehouse.sql")

# Effort in engineer days. Made up for this demo, and the page says so.
CONVERTED_DAYS, WRAPPER_DAYS, MONEY_DAYS = 0.5, 1.0, 0.5
MONEY_RANGE = "https://learn.microsoft.com/en-us/sql/t-sql/data-types/money-and-smallmoney-transact-sql"
MONEY = (
    "sqlglot writes MONEY as DECIMAL(15,4) and SMALLMONEY as DECIMAL(6,4). Both hold smaller numbers than on SQL Server "
    "(SMALLMONEY goes to 214,748.3647; DECIMAL(6,4) stops at 99.9999). A person widens them."
)
VARIABLE = "Uses a SQL Server variable (@...), which sqlglot turns into text Databricks does not read."
HARD = [
    ("cursor", r"\bCURSOR\b", 6.0, "Goes through rows one at a time (a cursor). sqlglot does not convert it."),
    ("loop", r"\bWHILE\b", 4.0, "Repeats in a loop (WHILE). sqlglot does not convert it."),
    ("text", r"\bsp_executesql\b", 7.0,
     "Builds SQL out of text while it runs. sqlglot cannot read inside the text, and table names there are not in the plan's order."),
    ("guard", r"\bBEGIN\s+(TRY|TRANSACTION)\b", 2.0,
     "Undoes its work when something fails (transaction or TRY). sqlglot does not convert that."),
]
CONTROL_LINE = re.compile(r"^\s*(BEGIN|END|BEGIN TRY|END TRY|BEGIN CATCH|END CATCH|WHILE\b.*)\s*;?\s*$", re.I)
UNCONVERTED_START = re.compile(
    r"^\s*(BEGIN|END|WHILE|DECLARE|OPEN|FETCH|CLOSE|DEALLOCATE|EXEC|SET\s+@|COMMIT|ROLLBACK|THROW)\b", re.I
)


def load_objects(text: str | None = None) -> list[dict]:
    text = SQL_FILE.read_text() if text is None else text
    objects = []
    for chunk in re.split(r"(?m)^GO\s*$", text):
        chunk = re.sub(r"(?m)^\s*--.*$", "", chunk).strip()
        if not chunk:
            continue
        head = re.match(r"CREATE\s+(TABLE|VIEW|PROCEDURE)\s+(\w+\.\w+)", chunk, re.I)
        if not head:
            raise ValueError(f"not a CREATE statement: {chunk[:60]}")
        objects.append({"name": head.group(2).lower(), "kind": head.group(1).lower(), "sql": chunk})
    return objects


def references(sql: str, known: set[str]) -> tuple[set[str], set[str]]:
    """Known object names among sqlglot's tokens: (all mentioned, written to). Text inside quotes is one token and is not seen."""
    tokens = sqlglot.Dialect.get_or_raise("tsql").tokenize(sql)
    seen, written = set(), set()
    for i in range(len(tokens) - 2):
        if tokens[i + 1].token_type != TokenType.DOT:
            continue
        name = f"{tokens[i].text}.{tokens[i + 2].text}".lower()
        if name not in known:
            continue
        seen.add(name)
        before = [t.text.upper() for t in tokens[max(0, i - 2):i]]
        if before[-1:] in (["MERGE"], ["UPDATE"]) or before in (["INSERT", "INTO"], ["DELETE", "FROM"]):
            written.add(name)
    return seen, written


def convert(statement: str) -> tuple[str | None, list[str]]:
    """One statement to Databricks SQL, or the reasons sqlglot could not do it."""
    try:
        trees = [t for t in sqlglot.parse(statement, read="tsql") if t is not None]
        if len(trees) != 1 or any(True for _ in trees[0].find_all(exp.Command)):
            return None, ["sqlglot does not understand this statement."]
        unknown = sorted({f.name.upper() for f in trees[0].find_all(exp.Anonymous)})
        if unknown:
            return None, [f"sqlglot does not know the function {', '.join(unknown)} and would copy it unchanged."]
        out = trees[0].sql(dialect="databricks", pretty=True, unsupported_level=sqlglot.ErrorLevel.RAISE)
        sqlglot.parse_one(out, read="databricks")
        if "${" in out:
            return None, [VARIABLE]
    except sqlglot.errors.SqlglotError as error:
        return None, [f"sqlglot could not convert it: {str(error).splitlines()[0][:140]}"]
    return out, []


def fragments(procedure_sql: str) -> list[str]:
    body = re.split(r"(?m)^BEGIN\s*$", procedure_sql, maxsplit=1)[1]
    body = body[: body.rstrip().rfind("END")]
    out, current = [], []
    for line in body.splitlines():
        if CONTROL_LINE.match(line):
            out += ["\n".join(current), line]
            current = []
            continue
        current.append(line)
        if line.rstrip().endswith(";"):
            out.append("\n".join(current))
            current = []
    out.append("\n".join(current))
    return [f.strip() for f in out if f.strip()]


def as_comment(text: str, note: str) -> str:
    return f"-- {note}\n" + "\n".join(f"--   {line}" for line in text.splitlines())


def analyze_object(obj: dict) -> dict:
    sql = obj["sql"]
    if obj["kind"] != "procedure":
        new, why = convert(sql)
        if not new:
            return {**obj, "status": "rewrite", "why": why, "new_sql": as_comment(sql, "A person writes this one."),
                    "days": 3.0, "converted": []}
        money = re.search(r"\b(SMALL)?MONEY\b", sql, re.I)
        return {**obj, "status": "finish" if money else "auto", "why": [MONEY] if money else [], "new_sql": new,
                "days": CONVERTED_DAYS + (MONEY_DAYS if money else 0), "converted": [new]}
    hard = [(days, text) for _, pattern, days, text in HARD if re.search(pattern, sql, re.I)]
    parts, converted, missed = [], [], []
    for piece in fragments(sql):
        if re.match(r"SET\s+NOCOUNT", piece, re.I):
            parts.append("-- SET NOCOUNT ON is left out: it only hides row counts on SQL Server.")
            continue
        if UNCONVERTED_START.match(piece):
            parts.append(as_comment(piece, "not converted"))
            continue
        new, why = convert(piece)
        if new:
            converted.append(new)
            parts.append(new + ";")
        else:
            missed += why
            parts.append(as_comment(piece, "not converted"))
    why = [text for _, text in hard]
    days = WRAPPER_DAYS + sum(d for d, _ in hard)
    why += sorted(set(missed))
    if missed and not hard:
        days += 2.0
    if why:
        status = "rewrite"
    else:
        status = "finish"
        why = ["Every statement inside was converted. sqlglot does not write the procedure around them, so a person does."]
    header = f"-- {obj['name']}: the procedure around these statements is written by a person.\n\n"
    return {**obj, "status": status, "why": why, "new_sql": header + "\n\n".join(parts), "days": days, "converted": converted}


def analyze(text: str | None = None) -> list[dict]:
    objects = load_objects(text)
    known = {o["name"] for o in objects}
    tables = {o["name"] for o in objects if o["kind"] == "table"}
    out, refs, writers = [], {}, {}
    for obj in objects:
        seen, written = references(obj["sql"], known)
        seen.discard(obj["name"])
        refs[obj["name"]] = (seen, written)
        for table in written & tables:
            writers.setdefault(table, set()).add(obj["name"])
    for obj in objects:
        name = obj["name"]
        seen, written = refs[name]
        needs = set(seen)
        for table in seen - written:
            needs |= writers.get(table, set()) - {name}
        out.append({**analyze_object(obj), "needs": sorted(needs)})
    return out
