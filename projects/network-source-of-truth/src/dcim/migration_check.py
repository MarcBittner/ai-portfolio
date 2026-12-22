"""Flags migration SQL that would block writes on a large table. Run in CI against every migration."""

import re

RULES = [
    ("index-not-concurrent", r"\bCREATE\s+(UNIQUE\s+)?INDEX\b(?!\s+CONCURRENTLY)", "CREATE INDEX blocks writes; use CONCURRENTLY"),
    ("set-not-null", r"\bALTER\s+COLUMN\s+\S+\s+SET\s+NOT\s+NULL\b", "scans the whole table under an exclusive lock"),
    ("type-change", r"\bALTER\s+COLUMN\s+\S+\s+(SET\s+DATA\s+)?TYPE\b", "may rewrite the table"),
    ("drop-column", r"\bDROP\s+COLUMN\b", "running code may still read it; remove in two releases"),
    ("rename", r"\bRENAME\s+(COLUMN|TO)\b", "old code breaks during a rolling deploy"),
]


def check(sql, large_tables=()):
    """Statements on tables created in the same script are safe, so only `large_tables` are judged."""
    found = []
    for statement in filter(None, (s.strip() for s in sql.split(";"))):
        if large_tables and not any(re.search(rf'\b{t}\b', statement) for t in large_tables):
            continue
        found += [{"rule": rule, "why": why, "statement": statement} for rule, pat, why in RULES if re.search(pat, statement, re.I)]
    return found
