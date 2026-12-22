"""Data modeling standards as code: reads T-SQL or Delta DDL, reports each breach with its line.

    python -m provider_survivorship.standards <file or folder>    # exit 1 on any breach
"""

import re
import sys
from pathlib import Path

SNAKE = re.compile(r"[a-z][a-z0-9_]*")
SENSITIVE = re.compile(r"(ssn|social_security|birth|dob|tax_id|dea_number|home_address|personal_email)", re.I)
CREATE = re.compile(r"CREATE\s+(?:OR\s+REPLACE\s+)?TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?([\w.\[\]`]+)\s*\(", re.I)
NOT_COLUMN = ("primary", "constraint", "foreign", "unique", "check", "period", "index")

RULES = {
    "naming": "Table and column names are lower snake_case",
    "primary-key": "Every table declares a primary key",
    "lineage": "Every table records source_system and load_batch_id",
    "scd2": "A history table has valid_from, valid_to and is_current",
    "sensitive": "A sensitive column carries a 'classification:' comment",
    "types": "No FLOAT or REAL, and no unbounded (MAX) strings",
}


def _strip(name: str) -> str:
    return re.sub(r"[\[\]`]", "", name)


def _columns(sql: str, start: int):
    """Yield (offset, text) for each top-level item between the parentheses opened just before start."""
    depth, item, comment = 1, start, False
    for i in range(start, len(sql)):
        ch = sql[i]
        if comment:
            comment = ch != "\n"
        elif sql.startswith("--", i):
            comment = True
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                yield item, sql[item:i]
                return
        elif ch == "," and depth == 1:
            # a trailing comment on the same line belongs to this column
            end = sql.find("\n", i)
            tail = sql[i + 1 : end if end >= 0 else len(sql)]
            stop = end if tail.lstrip().startswith("--") and end >= 0 else i
            yield item, sql[item:stop]
            item = stop + 1


def check(sql: str) -> list[dict]:
    findings = []

    def add(rule, offset, table, detail):
        findings.append({"rule": rule, "line": sql.count("\n", 0, offset) + 1, "table": table, "detail": detail,
                         "standard": RULES[rule]})

    for match in CREATE.finditer(sql):
        table = _strip(match.group(1))
        short = table.split(".")[-1]
        if not SNAKE.fullmatch(short):
            add("naming", match.start(), table, f"table name '{short}'")
        names, has_key = set(), False
        for offset, raw in _columns(sql, match.end()):
            code = re.sub(r"--[^\n]*", "", raw).strip().lstrip(",").strip()
            if not code:
                continue
            at = offset + raw.find(code.split()[0])
            has_key |= bool(re.search(r"PRIMARY\s+KEY", code, re.I))
            if code.split()[0].lower() in NOT_COLUMN:
                continue
            column = _strip(code.split()[0])
            names.add(column.lower())
            if not SNAKE.fullmatch(column):
                add("naming", at, table, f"column '{column}'")
            if SENSITIVE.search(column) and "classification:" not in raw.lower():
                add("sensitive", at, table, f"column '{column}' has no classification")
            if re.search(r"\b(FLOAT|REAL)\b|\(\s*MAX\s*\)", code, re.I):
                add("types", at, table, f"column '{column}'")
        if not has_key:
            add("primary-key", match.start(), table, "no primary key")
        missing = [c for c in ("source_system", "load_batch_id") if c not in names]
        if missing:
            add("lineage", match.start(), table, "missing " + ", ".join(missing))
        if short.lower().endswith("_history"):
            missing = [c for c in ("valid_from", "valid_to", "is_current") if c not in names]
            if missing:
                add("scd2", match.start(), table, "missing " + ", ".join(missing))
    return findings


def main(argv: list[str]) -> int:
    root = Path(argv[0])
    files = sorted(root.rglob("*.sql")) if root.is_dir() else [root]
    total = 0
    for f in files:
        for x in check(f.read_text()):
            total += 1
            print(f"{f}:{x['line']}: [{x['rule']}] {x['table']}: {x['detail']}")
    print(f"{len(files)} files, {total} findings")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
