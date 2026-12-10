"""Replay the workload before and after a change, then put the schema back."""

from __future__ import annotations

import http.client
import json
import threading
import time

from .changes import WORKLOAD, Change, Request
from .stack import Stack
from .verdict import compare, percentile, verdict

SAMPLES, WARMUP = 100, 15


def own_agency(caller: str) -> int | None:
    return None if caller == "anon" else int(caller.removeprefix("agency"))


class Gate:
    def __init__(self, stack: Stack) -> None:
        self.stack = stack
        self.lock = threading.Lock()

    def _replay(self, req: Request) -> dict:
        conn = http.client.HTTPConnection("127.0.0.1", self.stack.rest_port, timeout=15)
        token = self.stack.token(req.caller)
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        times: list[float] = []
        status, body = 0, b""
        try:
            for i in range(SAMPLES + WARMUP):
                start = time.perf_counter()
                conn.request("GET", req.path, headers=headers)
                res = conn.getresponse()
                body, status = res.read(), res.status
                if i >= WARMUP:  # PostgREST was just restarted
                    times.append((time.perf_counter() - start) * 1000)
                if status >= 300:
                    break
        finally:
            conn.close()
        data = json.loads(body or b"null")
        rows = data if status < 300 else []
        mine = own_agency(req.caller)
        return {
            "status": status,
            "rows": len(rows),
            "ids": [r.get("id") for r in rows],
            "keys": sorted(rows[0]) if rows else [],
            "by_id": {r.get("id"): r for r in rows},
            "foreign_rows": sum(1 for r in rows if r.get("agency_id", mine) != mine),
            "error": "" if status < 300 else (data or {}).get("message", ""),
            "p50": round(percentile(times or [0.0], 0.5), 2),
            "p99": round(percentile(times or [0.0], 0.99), 2),
        }

    def _measure(self) -> dict[str, dict]:
        return {r.id: self._replay(r) for r in WORKLOAD}

    def plan(self, req: Request) -> str:
        """The SQL plan Postgres picks for this request's filter, under the caller's policy."""
        sql = PLANS.get(req.id)
        if not sql:
            return ""
        mine = own_agency(req.caller)
        claims = json.dumps({"agency_id": mine})
        try:
            return self.stack.sql(
                f"SELECT set_config('request.jwt.claims', '{claims}', true);\n"
                f"SET LOCAL ROLE agent;\nEXPLAIN (COSTS OFF) {sql};",
                user="postgres",
            ).split("\n", 1)[-1][:900]
        except RuntimeError as exc:
            return str(exc)

    def run(self, change: Change, fix: str = "") -> dict:
        """Measure the current schema, apply change (and fix), measure again, restore."""
        with self.lock:
            base = self._measure()
            self.stack.sql(change.up)
            try:
                fix_error = ""
                if fix:
                    try:
                        self.stack.sql(fix + ";")
                    except RuntimeError as exc:
                        fix_error = str(exc)
                self.stack.reload()
                after = self._measure()
                results, findings = [], []
                for req in WORKLOAD:
                    found = compare(base[req.id], after[req.id])
                    findings += [{**f, "request": req.id} for f in found]
                    results.append({
                        "id": req.id, "caller": req.caller, "path": req.path,
                        "findings": found,
                        "before": _public(base[req.id]), "after": _public(after[req.id]),
                        "plan": self.plan(req) if found else "",
                    })
            finally:
                self._restore(change)
            return {"change": change.id, "verdict": verdict(findings), "findings": findings,
                    "results": results, "fix_error": fix_error, "samples": SAMPLES}

    def _restore(self, change: Change) -> None:
        # A fix may have already undone part of the change, so rebuild from a known state.
        try:
            self.stack.sql(change.down)
        except RuntimeError:
            self.stack.reset()
            return
        if self.stack.fingerprint() != self.stack.baseline:
            self.stack.reset()
            return
        self.stack.reload()


PLANS = {
    "recent-quotes": "SELECT id FROM quotes ORDER BY created_at DESC LIMIT 20",
    "high-risk-drafts": "SELECT id FROM quotes WHERE status = 'draft' AND risk_tier = 4 "
                        "ORDER BY created_at DESC LIMIT 20",
    "premiums": "SELECT id, premium FROM quote_prices ORDER BY id LIMIT 50",
    "report": "SELECT id, agency_id FROM quote_report LIMIT 50",
}


def _public(result: dict) -> dict:
    return {k: v for k, v in result.items() if k not in ("ids", "keys", "by_id")}
