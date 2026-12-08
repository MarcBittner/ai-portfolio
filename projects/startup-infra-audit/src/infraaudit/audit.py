from __future__ import annotations

import difflib
import json
import math
import threading
import time
from collections import Counter

from .rules import PILLARS, RULES, WEIGHT, Files, Finding, kind_of, scan

MAX_FILES = 12
MAX_BYTES = 200_000
MAX_SESSIONS = 300
SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}


class AuditError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.message, self.status = message, status


def validate(files: dict) -> Files:
    if not isinstance(files, dict) or not files:
        raise AuditError("send at least one file", 422)
    if len(files) > MAX_FILES:
        raise AuditError(f"at most {MAX_FILES} files", 422)
    clean: Files = {}
    for path, text in files.items():
        if not isinstance(path, str) or not isinstance(text, str) or not path.strip() or ".." in path.split("/"):
            raise AuditError("each file needs a relative path and text", 422)
        clean[path.strip().lstrip("/")] = text.replace("\r\n", "\n")
    if sum(len(t) for t in clean.values()) > MAX_BYTES:
        raise AuditError("files are too large (200 KB total)", 413)
    if all(kind_of(p) == "other" for p in clean):
        raise AuditError("no Terraform, workflow, Dockerfile or Kubernetes file recognised: "
                         "name files *.tf, .github/workflows/*.yml, Dockerfile or *.yaml", 422)
    return clean


def fingerprint(f: Finding) -> tuple:
    return (f.rule, f.file, json.dumps(f.facts, sort_keys=True))


def priority(f: Finding) -> float:
    return round(WEIGHT[RULES[f.rule].severity] / RULES[f.rule].effort, 2)


def scores(findings: list[Finding]) -> dict[str, int]:
    out = {p: 100 for p in PILLARS}
    for f in findings:
        r = RULES[f.rule]
        out[r.pillar] = max(0, out[r.pillar] - WEIGHT[r.severity])
    out["overall"] = round(sum(out[p] for p in PILLARS) / len(PILLARS))
    return out


class Session:
    def __init__(self, files: Files, source: str):
        self.original = dict(files)
        self.files = dict(files)
        self.source = source
        self.applied: list[dict] = []
        self.explains = 0
        self.touched = time.time()
        self.baseline = scores(scan(files))
        self.findings = self._scan()

    def _scan(self) -> dict[str, Finding]:
        return {f.id: f for f in scan(self.files)}

    def get(self, fid: str) -> Finding:
        if fid not in self.findings:
            raise AuditError("unknown or already fixed finding", 404)
        return self.findings[fid]

    def apply(self, fid: str) -> dict:
        f = self.get(fid)
        if f.fix is None:
            raise AuditError("no safe automatic fix for this finding: change it by hand", 409)
        before = Counter(fingerprint(x) for x in self.findings.values())
        patched = f.fix(dict(self.files))
        after = {x.id: x for x in scan(patched)}
        now = Counter(fingerprint(x) for x in after.values())
        if now[fingerprint(f)] >= before[fingerprint(f)] or (now - before):
            raise AuditError("fix rejected: re-scan shows the finding remains or a new one appears", 409)
        self.files = patched
        self.findings = after
        entry = {"id": fid, "rule": f.rule, "file": f.file, "usd_month": f.usd_month, "minutes_week": f.minutes_week}
        self.applied.append(entry)
        return entry

    def diff(self) -> str:
        out = []
        for path in sorted(set(self.original) | set(self.files)):
            a = self.original.get(path, "").splitlines(keepends=True)
            b = self.files.get(path, "").splitlines(keepends=True)
            if a != b:
                out += difflib.unified_diff(a, b, f"a/{path}", f"b/{path}")
        return "".join(out)

    def finding_json(self, f: Finding) -> dict:
        r = RULES[f.rule]
        return {"id": f.id, "rule": f.rule, "title": r.title, "pillar": r.pillar, "severity": r.severity,
                "file": f.file, "line": f.line, "facts": f.facts, "fixable": f.fix is not None,
                "priority": priority(f), "effort": r.effort, "usd_month": f.usd_month,
                "minutes_week": f.minutes_week, "meaning": r.meaning}

    def plan(self) -> list[dict]:
        ranked = sorted(self.findings.values(),
                        key=lambda f: (-priority(f), SEVERITY_ORDER[RULES[f.rule].severity], f.id))
        return [self.finding_json(f) for f in ranked]

    def snapshot(self) -> dict:
        found = self.plan()
        saved = math.fsum(a["usd_month"] for a in self.applied)
        return {"source": self.source, "findings": found, "scores": scores(list(self.findings.values())),
                "baseline": self.baseline, "applied": self.applied, "files": sorted(self.files),
                "saved_usd_month": round(saved, 2),
                "saved_minutes_week": round(math.fsum(a["minutes_week"] for a in self.applied), 1),
                "open_usd_month": round(math.fsum(f["usd_month"] for f in found if f["usd_month"] > 0), 2),
                "open_minutes_week": round(math.fsum(f["minutes_week"] for f in found), 1),
                "diff_lines": self.diff().count("\n")}


class Store:
    def __init__(self):
        self._items: dict[str, Session] = {}
        self._lock = threading.Lock()

    def put(self, sid: str, s: Session) -> None:
        if not sid or len(sid) > 64:
            raise AuditError("missing session", 422)
        with self._lock:
            if len(self._items) >= MAX_SESSIONS:
                oldest = min(self._items, key=lambda k: self._items[k].touched)
                del self._items[oldest]
            self._items[sid] = s

    def get(self, sid: str) -> Session:
        with self._lock:
            s = self._items.get(sid)
        if s is None:
            raise AuditError("session expired: run the audit again", 404)
        s.touched = time.time()
        return s
