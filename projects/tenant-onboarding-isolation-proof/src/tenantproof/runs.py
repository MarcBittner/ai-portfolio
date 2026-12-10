"""One pipeline run: gates, isolation tests, hash-chained evidence, then human approval before apply."""

from __future__ import annotations

import hashlib
import json
from collections import OrderedDict
from threading import Lock

from . import isolation, platform, render
from .spec import EXISTING, TenantSpec


def gates(spec: TenantSpec, asked_risks: list[str]) -> list[dict]:
    return [
        {"title": "Tenant name is new", "ok": spec.name not in EXISTING,
         "detail": f"{spec.name} {'already exists' if spec.name in EXISTING else 'is not in use'}"},
        {"title": "No forbidden asks in the request", "ok": not asked_risks,
         "detail": ", ".join(asked_risks) or "no public access, broad role, shared key or skipped check"},
        {"title": "Quota fits the shared pool", "ok": spec.vcpu <= 128 and spec.memory_gib <= 512,
         "detail": f"{spec.vcpu} vCPU / {spec.memory_gib} GiB against a limit of 128 / 512"},
    ]


def chain(records: list[dict]) -> list[dict]:
    prev, out = "0" * 64, []
    for seq, record in enumerate(records, 1):
        body = json.dumps({**record, "seq": seq, "prev": prev}, sort_keys=True)
        prev = hashlib.sha256(body.encode()).hexdigest()
        out.append({**record, "seq": seq, "hash": prev})
    return out


def run(spec: TenantSpec, asked_risks: list[str], fault: str = "") -> dict:
    name_taken = spec.name in EXISTING
    tenants = platform.build(spec)
    if fault:
        platform.inject(tenants, spec.name, fault)
    checks = gates(spec, asked_risks)
    tests = isolation.run(tenants, spec.name)
    blocked = [c["title"] for c in checks if not c["ok"]] + [t["id"] for t in tests if not t["ok"]]
    t = tenants[spec.name]
    stages = [
        ("project", f"{t['project']} in {t['folder']}"),
        ("IAM + Workload Identity", f"{t['service_account']} bound to namespace/sa {t['workload_identity']}"),
        ("network", f"Shared VPC service project, perimeter {t['perimeter']}, default-deny policy"),
        ("encryption key", t["data_key"]),
        ("quota", f"{t['quota']['vcpu']} vCPU, {t['quota']['memory_gib']} GiB"),
        ("log view", t["log_view"]),
    ]
    evidence = chain([{"test": r["id"], "controls": r["controls"], "result": "pass" if r["ok"] else "FAIL",
                       "detail": r["detail"]} for r in tests])
    return {"tenant": spec.name, "name_taken": name_taken, "stages": [{"stage": s, "value": v} for s, v in stages],
            "gates": checks, "tests": tests, "evidence": evidence, "files": render.render(t),
            "status": "blocked" if blocked else "awaiting approval", "blocked_by": blocked, "_tenants": tenants}


class ChangeError(Exception):
    pass


class Store:
    def __init__(self, cap: int = 200) -> None:
        self._runs: OrderedDict[str, dict] = OrderedDict()
        self._lock = Lock()
        self._cap = cap

    def put(self, session: str, result: dict) -> None:
        with self._lock:
            self._runs[session] = result
            self._runs.move_to_end(session)
            while len(self._runs) > self._cap:
                self._runs.popitem(last=False)

    def _get(self, session: str) -> dict:
        if session not in self._runs:
            raise ChangeError("run the pipeline first")
        return self._runs[session]

    def approve(self, session: str) -> dict:
        with self._lock:
            result = self._get(session)
            if result["status"] == "blocked":
                raise ChangeError("refused: blocked by " + ", ".join(result["blocked_by"]))
            if result["status"] != "awaiting approval":
                raise ChangeError(f"tenant is already {result['status']}")
            result["status"] = "onboarded (simulated)"
            return {"status": result["status"]}

    def offboard(self, session: str) -> dict:
        with self._lock:
            result = self._get(session)
            if not result["status"].startswith("onboarded"):
                raise ChangeError("only an onboarded tenant can be offboarded")
            out = isolation.offboard(result["_tenants"], result["tenant"])
            result["status"] = "offboarded (simulated)"
            return {"status": result["status"], **out}
