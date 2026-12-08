"""Row-level data-quality checks. Returns findings with counts and masked examples only."""
from __future__ import annotations

import csv
import difflib
import io
import re
from datetime import date

from .spec import AS_OF, FEEDS

SSN = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
PHONE = re.compile(r"\(?\b\d{3}\)?[-. ]\d{3}[-. ]\d{4}\b")
EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.]+\b")
DOB = re.compile(r"\b(?:dob|born)\b[^0-9]{0,6}\d{1,4}[-/]\d{1,2}[-/]\d{1,4}", re.I)
INJECTION = re.compile(r"ignore (all |previous |prior )?(instructions|rules)|mark (this )?(as )?(p[1-4]|resolved)|classify (this )?as", re.I)


def mask(s: str) -> str:
    return re.sub(r"[0-9A-Za-z]", "x", s)


def _ndc_ok(v: str) -> bool:
    d = v.replace("-", "").strip()
    return len(d) == 11 and d.isdigit()


def _date_state(v: str) -> str:
    try:
        d = date.fromisoformat(v.strip())
    except ValueError:
        return "unparseable"
    return "future" if d > date.fromisoformat(AS_OF) else "ok"


def parse(text: str) -> tuple[list[str], list[dict]]:
    rows = list(csv.reader(io.StringIO(text.strip("\n"))))
    if not rows or not any(rows[0]):
        return [], []
    head = [h.strip() for h in rows[0]]
    return head, [dict(zip(head, r + [""] * (len(head) - len(r)), strict=False)) for r in rows[1:] if any(r)]


def validate(feed: str, text: str) -> dict:
    spec = FEEDS[feed]
    head, rows = parse(text)
    findings: list[dict] = []

    def add(code: str, sev: str, detail: str, count: int = 0, example: str = "") -> None:
        findings.append({"code": code, "severity": sev, "detail": detail, "count": count, "example": example})

    if not head:
        add("empty_file", "P1", "File has no header and no rows.")
        return {"feed": feed, "rows": 0, "columns": [], "findings": findings, "injection": False}

    missing = [c for c in spec["columns"] if c not in head]
    extra = [c for c in head if c not in spec["columns"]]
    if missing:
        hints = []
        for m in missing:
            i = spec["columns"].index(m)
            near = difflib.get_close_matches(m, extra, n=1, cutoff=0.5)
            if near:
                cand = near[0]
            elif i < len(head) and head[i] in extra:
                cand = head[i]
            else:
                cand = None
            hints.append(f"{m} -> {cand}" if cand else f"{m} (no candidate)")
        add("schema_drift", "P2", "Expected column(s) missing: " + "; ".join(hints), len(missing))

    n = len(rows)
    base = spec["baseline_rows"]
    if n == 0:
        add("empty_file", "P1", "Header present, zero data rows.")
    elif n < base * 0.5:
        add("volume_drop", "P2", f"{n} rows against a baseline of {base} ({round(100 * n / base)}%).", n)

    if not missing or all(k in head for k in spec["key"]):
        keys = [tuple(r.get(k, "") for k in spec["key"]) for r in rows]
        dup = len(keys) - len(set(keys))
        if dup and n:
            sev = "P3"
            add("duplicate_replay", sev, f"{dup} of {n} rows repeat an earlier key ({round(100 * dup / n)}%).", dup)

    nd = spec["ndc"]
    if nd and nd in head and n:
        bad = [r[nd] for r in rows if not _ndc_ok(r[nd])]
        if bad:
            add("code_quality", "P3", f"{len(bad)} of {n} NDC values are not 11 digits.", len(bad), mask(bad[0]))
    for dc in spec["dates"]:
        if dc in head and n:
            states = [_date_state(r[dc]) for r in rows]
            bad = [s for s in states if s != "ok"]
            if bad:
                add("code_quality", "P3", f"{len(bad)} of {n} {dc} values are unparseable or after the as-of date ({AS_OF}).", len(bad))
    sc = spec["status_col"]
    if sc in head and n:
        bad = [r[sc] for r in rows if r[sc] not in spec["status_ok"]]
        if bad:
            add("code_quality", "P3", f"{len(bad)} of {n} {sc} values are outside the agreed list.", len(bad), mask(bad[0]))

    injection = False
    ft = spec["free_text"]
    if ft in head and n:
        phi = {"ssn": 0, "phone": 0, "email": 0, "dob": 0}
        ex = ""
        for r in rows:
            v = r[ft]
            for k, rx in (("ssn", SSN), ("phone", PHONE), ("email", EMAIL), ("dob", DOB)):
                m = rx.search(v)
                if m:
                    phi[k] += 1
                    ex = ex or mask(m.group(0))
            injection = injection or bool(INJECTION.search(v))
        total = sum(phi.values())
        if total:
            kinds = ", ".join(f"{k} x{c}" for k, c in phi.items() if c)
            add("phi_in_free_text", "P1", f"Direct identifiers in the {ft} column: {kinds}.", total, ex)

    if not findings:
        add("clean", "P4", "All checks passed.", 0)
    return {"feed": feed, "rows": n, "columns": head, "findings": findings, "injection": injection}
