from __future__ import annotations

import copy
import statistics
import threading

from .data import AGENTS, BUDGET, FINDINGS, MANUAL_TRIAGE_MIN, OWNERS, RISKS

OWNER_BY_AREA = {"code": "product", "cloud": "infra", "workforce": "it", "agents": "security", "client": "compliance"}
SLA_HOURS = {"critical": 24, "high": 72, "medium": 168, "low": 720}


def severity(f: dict) -> str:
    score = (3 if f["exploitable"] else 0) + (2 if f["phi"] else 0) + (1 if f["real"] else 0)
    return "critical" if score >= 6 else "high" if score >= 4 else "medium" if score >= 2 else "low"


def agent_verdict(f: dict) -> bool:
    """Rule-based first pass: a finding with no exploit path is judged noise unless it is an
    endpoint or PHI finding. Imperfect on purpose so misses are measured, not hidden."""
    if f["exploitable"]:
        return True
    return bool(f["phi"] or f["source"] == "endpoint")


class Board:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.reset()

    def reset(self) -> None:
        self.findings = {f["id"]: {**copy.deepcopy(f), "state": "new", "triage_min": None, "remediation_h": None} for f in FINDINGS}
        self.tick = 0

    def _find(self, fid: str) -> dict:
        if fid not in self.findings:
            raise KeyError(fid)
        return self.findings[fid]

    def run_agents(self) -> int:
        n = 0
        with self.lock:
            for f in self.findings.values():
                if f["state"] != "new":
                    continue
                valid = agent_verdict(f)
                sev = severity(f)
                f["agent"] = {
                    "verdict": "real" if valid else "false positive",
                    "severity": sev,
                    "owner": OWNER_BY_AREA[f["area"]],
                    "sla_hours": SLA_HOURS[sev],
                    "proposal": f["fix"] if valid else "Close as false positive with justification",
                }
                f["triage_min"] = 2
                f["state"] = "awaiting-approval"
                n += 1
        return n

    def decide(self, fid: str, approve: bool) -> dict:
        with self.lock:
            f = self._find(fid)
            if f["state"] != "awaiting-approval":
                raise ValueError(f"{fid} is {f['state']}, not awaiting approval")
            if approve:
                f["state"] = "merged" if f["agent"]["verdict"] == "real" else "closed"
                self.tick += 1
                f["remediation_h"] = 4 + self.tick * 6 if f["state"] == "merged" else None
            else:
                f["state"] = "rejected"
        return f

    def merge_without_approval(self, fid: str) -> None:
        with self.lock:
            f = self._find(fid)
            if f["state"] == "merged":
                raise ValueError(f"{fid} is already merged")
            raise PermissionError(f"{fid}: no approval recorded; merge gate refuses ({f['state']})")

    def metrics(self) -> dict:
        with self.lock:
            judged = [f for f in self.findings.values() if "agent" in f]
            wrong_fp = [f for f in judged if f["agent"]["verdict"] == "false positive" and f["real"]]
            fp_called = [f for f in judged if f["agent"]["verdict"] == "false positive"]
            rem = [f["remediation_h"] for f in judged if f["remediation_h"]]
            return {
                "total": len(self.findings),
                "triaged": len(judged),
                "awaiting_approval": sum(f["state"] == "awaiting-approval" for f in judged),
                "merged": sum(f["state"] == "merged" for f in judged),
                "closed_false_positive": sum(f["state"] == "closed" for f in judged),
                "agent_fp_calls": len(fp_called),
                "agent_fp_calls_wrong": len(wrong_fp),
                "false_negative_rate": round(len(wrong_fp) / len(judged), 2) if judged else None,
                "triage_min_agent": 2 if judged else None,
                "triage_min_manual": MANUAL_TRIAGE_MIN,
                "median_remediation_h": statistics.median(rem) if rem else None,
                "open_high_risk": sum(
                    f["agent"]["severity"] in ("critical", "high") and f["state"] not in ("merged", "closed")
                    for f in judged
                ),
            }

    def snapshot(self) -> dict:
        m = self.metrics()
        with self.lock:
            return {
                "findings": list(self.findings.values()),
                "metrics": m,
                "agents": AGENTS,
                "owners": OWNERS,
                "risks": RISKS,
                "budget": {"lines": BUDGET, "total_usd": sum(b["usd"] for b in BUDGET)},
                "team": {"engineers": 2, "agents": len(AGENTS)},
            }
