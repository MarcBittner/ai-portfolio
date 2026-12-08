"""Self-service exceptions within documented rules; anything outside them escalates."""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from . import data

MAX_DAYS = {"high": 14, "medium": 90, "low": 180}
MIN_REASON = 30


class Registry:
    def __init__(self) -> None:
        self.items = [dict(e) for e in data.SEED_EXCEPTIONS]
        self.audit: list[dict[str, Any]] = [{"at": e["requested"], "who": e["owner"], "event": f"requested and auto-approved {e['id']}", "exception": e["id"]} for e in self.items]

    def request(self, req: dict[str, Any]) -> dict[str, Any]:
        f = next((x for x in data.FINDINGS if x["id"] == req.get("finding")), None)
        sev = f["severity"] if f else req.get("severity", "medium")
        check = f["check"] if f else req.get("check", "sast")
        problems, escalate = [], False
        owner = (req.get("owner") or "").strip()
        reason = (req.get("reason") or "").strip()
        if owner not in data.OWNERS:
            problems.append("owner must be a person in the team directory (the one who will revisit it)")
        if len(reason) < MIN_REASON:
            problems.append(f"justification needs at least {MIN_REASON} characters saying why the risk is acceptable")
        try:
            expiry = date.fromisoformat(req.get("expiry", ""))
        except ValueError:
            expiry = None
            problems.append("expiry must be a date (YYYY-MM-DD)")
        if expiry is not None:
            if expiry <= data.TODAY:
                problems.append("expiry must be in the future")
            elif sev in MAX_DAYS and expiry > data.TODAY + timedelta(days=MAX_DAYS[sev]):
                problems.append(f"{sev} findings may be excepted for at most {MAX_DAYS[sev]} days (latest {data.TODAY + timedelta(days=MAX_DAYS[sev])})")
        if sev == "critical":
            escalate = True
            problems.append("critical findings are outside self-service: sent to Security leadership with the specialist analysis")
        if check == "secrets" and sev in ("critical", "high") and not (f and f.get("compensating")):
            escalate = True
            problems.append("a live secret is rotated, not excepted")
        status = "escalated" if escalate else "rejected" if problems else "approved"
        rec = {"id": f"EX-{len(self.items) + 1}", "rule": req.get("rule") or (f["rule"] if f else "?"), "repo": req.get("repo") or (f["repo"] if f else "?"), "finding": req.get("finding"),
               "owner": owner, "reason": reason, "expiry": req.get("expiry"), "requested": data.TODAY.isoformat(), "status": status, "problems": problems, "severity": sev}
        self.items.append(rec)
        self.audit.append({"at": data.TODAY.isoformat(), "who": owner or "unknown", "event": f"request {rec['id']} {status}" + (f": {'; '.join(problems)}" if problems else ""), "exception": rec["id"]})
        return rec

    def active(self) -> list[dict[str, Any]]:
        return [e for e in self.items if e["status"] == "approved" and date.fromisoformat(e["expiry"]) >= data.TODAY]

    def expired(self) -> list[dict[str, Any]]:
        return [e for e in self.items if e["status"] == "approved" and date.fromisoformat(e["expiry"]) < data.TODAY]

    def repeated(self, min_requests: int = 3, min_repos: int = 2) -> list[dict[str, Any]]:
        by_rule: dict[str, list[dict[str, Any]]] = {}
        for e in self.items:
            if e["status"] == "approved":
                by_rule.setdefault(e["rule"], []).append(e)
        out = []
        for rule, items in by_rule.items():
            repos = sorted({e["repo"] for e in items})
            if len(items) >= min_requests and len(repos) >= min_repos:
                out.append({"rule": rule, "count": len(items), "repos": repos, "exceptions": [e["id"] for e in items], "pr": policy_pr(rule, repos, [e["reason"] for e in items])})
        return out


def policy_pr(rule: str, repos: list[str], reasons: list[str]) -> dict[str, Any]:
    review = (data.TODAY + timedelta(days=90)).isoformat()
    path = "**/tests/fixtures/**" if "test" in rule else "<narrow glob agreed with the owning team>"
    yml = (f"# .delivery/policy.yml\nsuppressions:\n  - rule: {rule}\n    paths: [\"{path}\"]\n    repos: [{', '.join(repos)}]\n"
           f"    reason: \"{reasons[0].rstrip('.')}\"\n    review_by: {review}\n    owner: security-platform\n")
    return {"title": f"Replace {len(reasons)} repeated exceptions for {rule} with one path-scoped suppression", "file": ".delivery/policy.yml", "diff": yml, "review_by": review}
