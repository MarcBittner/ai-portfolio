"""Deterministic scan of a ColdFusion module against the data dictionary.
Findings are what a migration has to act on; the model never produces them."""

from __future__ import annotations

import re

from strangler.samples import SCHEMA

QUERY = re.compile(r"<cfquery\b[^>]*>(.*?)</cfquery>", re.S | re.I)
PARAM = re.compile(r"<cfqueryparam\b[^>]*?value\s*=\s*\"#([^#\"]+)#\"[^>]*>", re.I)
INTERP = re.compile(r"#([^#\n]+)#")
PROC = re.compile(r"<cfstoredproc\b[^>]*procedure\s*=\s*\"([^\"]+)\"", re.I)
LOG = re.compile(r"<cflog\b[^>]*text\s*=\s*\"([^\"]*)\"", re.I)
TABLE = re.compile(r"\b(?:FROM|JOIN|INTO|UPDATE)\s+(?:dbo\.)?(\w+)", re.I)
TSQL = {
    "TOP n": re.compile(r"\bSELECT\s+TOP\s+\d+", re.I),
    "WITH (NOLOCK)": re.compile(r"WITH\s*\(\s*NOLOCK\s*\)", re.I),
    "ISNULL()": re.compile(r"\bISNULL\s*\(", re.I),
    "GETDATE()": re.compile(r"\bGETDATE\s*\(\s*\)", re.I),
    "@@IDENTITY": re.compile(r"@@IDENTITY|SCOPE_IDENTITY\s*\(\s*\)", re.I),
    "dbo. prefix": re.compile(r"\bdbo\.", re.I),
}
CLASS_ORDER = ("PCI", "PHI", "PII")


def _line(src: str, pos: int) -> int:
    return src.count("\n", 0, pos) + 1


def _word(col: str, text: str) -> bool:
    return re.search(rf"(?<![\w$]){re.escape(col)}(?!\w)", text, re.I) is not None


def queries(src: str) -> list[dict]:
    out = []
    for m in QUERY.finditer(src):
        body = m.group(1)
        params: list[str] = []

        def sub(pm: re.Match, params: list[str] = params) -> str:
            params.append(pm.group(1).strip())
            return f"${len(params)}"

        sql = " ".join(PARAM.sub(sub, body).split())
        interp = INTERP.findall(sql)
        out.append({"sql": sql, "params": params, "interpolated": interp, "line": _line(src, m.start()),
                    "tables": sorted({t.lower() for t in TABLE.findall(sql)})})
    return out


def scan(src: str) -> dict:
    qs = queries(src)
    findings: list[dict] = []

    def add(kind: str, severity: str, line: int, text: str) -> None:
        findings.append({"id": f"F{len(findings) + 1}", "kind": kind, "severity": severity,
                         "line": line, "text": text})

    tables = sorted({t for q in qs for t in q["tables"]})
    touched: dict[str, list[str]] = {}
    sql_text = " ".join(q["sql"] for q in qs)
    outside = QUERY.sub(" ", src)
    for t in tables:
        for col, cls in SCHEMA.get(t, {}).items():
            if not cls:
                continue
            star = re.search(rf"SELECT\s+(?:\w+\.)?\*\s+FROM\s+(?:dbo\.)?{t}\b", sql_text, re.I)
            if star or _word(col, sql_text) or _word(col, outside):
                touched.setdefault(cls, []).append(f"{t}.{col}")

    for q in qs:
        for expr in q["interpolated"]:
            add("sql-injection", "high", q["line"], f"#{expr}# is built into the SQL text, not bound as a parameter")
    for m in LOG.finditer(src):
        hit = [c for cols in touched.values() for c in cols if _word(c.split(".")[1], m.group(1))]
        if hit:
            add("sensitive-in-log", "high", _line(src, m.start()),
                f"log line writes {', '.join(sorted(hit))}")
    for name, rx in TSQL.items():
        if rx.search(sql_text):
            add("tsql-construct", "info", next(q["line"] for q in qs if rx.search(q["sql"])),
                f"{name} has no direct Postgres form")
    for m in PROC.finditer(src):
        add("stored-proc", "medium", _line(src, m.start()),
            f"{m.group(1)} holds business rules that must be read and rewritten by hand")

    classes = [c for c in CLASS_ORDER if c in touched]
    lines = src.count("\n") + 1
    complexity = lines + 8 * sum(f["kind"] == "stored-proc" for f in findings) + 2 * sum(
        f["kind"] == "tsql-construct" for f in findings)
    return {"tables": tables, "queries": len(qs), "touches": {c: sorted(set(touched[c])) for c in classes},
            "classes": classes, "findings": findings, "complexity": complexity}
