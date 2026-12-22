"""Findings, priority, the fix workflow, mitigation and the numbers leadership reads."""

from .data import ADVISORIES, DRAFTS, REPOS, SCANNER_OUTPUT, UNTRUSTED_NOTES
from .gates import check, diff

# Days an owner has before the finding is overdue, by priority.
SLA_DAYS = {"P1": 14, "P2": 30, "P3": 90}
AGENT = "fix-agent"
AGENT_SCOPES = ("read repository", "open pull request")

TITLES = {
    "sql-injection": "SQL injection in plan lookup",
    "vulnerable-dependency": "Token library with a known signature bypass",
    "unsafe-yaml-load": "Layout loader can run code from a file",
    "shell-injection": "Report name reaches a shell",
    "public-bucket": "Receipts bucket is publicly readable",
    "runs-as-root": "Container runs as root",
}
SEVERITY = {"critical": 40, "error": 30, "high": 30, "warning": 20, "medium": 20}
ISOLATION = {
    "vulnerable-dependency": "Require a gateway-verified token in front of the service.",
    "sql-injection": "Block requests whose account id is not alphanumeric at the gateway.",
    "shell-injection": "Turn off the report export route at the gateway.",
    "public-bucket": "Block public access at the account level.",
    "unsafe-yaml-load": "Stop accepting uploaded layout files.",
    "runs-as-root": "Apply a restricted runtime profile to the worker.",
}


class Refused(Exception):
    pass


def normalise() -> list[dict]:
    """One finding per repo and rule, whichever tools reported it."""
    merged = {}
    for tool, rows in SCANNER_OUTPUT.items():
        for r in rows:
            repo = r.get("repo") or r.get("repository") or r.get("image_repo")
            rule = r.get("ruleId") or r.get("check") or r.get("policy") or "vulnerable-dependency"
            severity = r.get("severity") or r.get("level")
            f = merged.setdefault((repo, rule), {
                "repo": repo, "rule": rule, "line": r.get("line") or r.get("at") or 1, "tools": [],
                "severity": severity, "age": r["age"], "exploited": False})
            f["tools"].append(tool)
            f["exploited"] |= r.get("exploited", False)
            if SEVERITY[severity] > SEVERITY[f["severity"]]:
                f["severity"] = severity
    return list(merged.values())


def score(finding: dict, repo: dict) -> tuple[int, list[list]]:
    parts = [[f"Scanner severity: {finding['severity']}", SEVERITY[finding["severity"]]]]
    if finding["exploited"]:
        parts.append(["Being exploited now", 25])
    if repo["internet"]:
        parts.append(["Reachable from the internet", 15])
    if repo["data"] != "none":
        parts.append([f"Holds {repo['data']}", 10])
    if repo["tier"] == 1:
        parts.append(["Business-critical service", 10])
    return sum(p for _, p in parts), parts


class Desk:
    def __init__(self):
        self.reset()

    def reset(self):
        self.findings = {}
        rows = []
        for f in normalise():
            repo = REPOS[f["repo"]]
            points, parts = score(f, repo)
            priority = "P1" if points >= 65 else "P2" if points >= 45 else "P3"
            rows.append({**f, "score": points, "why": parts, "priority": priority,
                         "due_in": SLA_DAYS[priority] - f["age"], "status": "open",
                         "drafts": [], "isolated": False})
        for n, f in enumerate(sorted(rows, key=lambda f: (-f["score"], -f["age"])), 1):
            self.findings[f"F-{n}"] = {"id": f"F-{n}", **f}
        self.audit = []

    def log(self, actor, fid, what):
        self.audit.insert(0, {"n": len(self.audit) + 1, "actor": actor, "finding": fid, "what": what})

    def get(self, fid):
        if fid not in self.findings:
            raise KeyError(fid)
        return self.findings[fid]

    def view(self, fid):
        f = self.get(fid)
        repo = REPOS[f["repo"]]
        advisory = ADVISORIES.get("tokenlib", {}).get("id") if f["rule"] == "vulnerable-dependency" else None
        return {**f, "title": TITLES[f["rule"]], "advisory": advisory,
                "context": {k: repo[k] for k in ("unit", "owner", "team", "internet", "data", "tier")},
                "path": repo["path"], "code": repo["code"], "note": UNTRUSTED_NOTES.get(f["repo"]),
                "isolation": ISOLATION[f["rule"]], "more_drafts": len(f["drafts"]) < len(DRAFTS[f["repo"]])}

    def draft(self, fid):
        f = self.get(fid)
        if f["status"] in ("pull request", "fixed"):
            raise Refused("This finding already has a passing fix.")
        options = DRAFTS[f["repo"]]
        if len(f["drafts"]) >= len(options):
            raise Refused("No further drafts.")
        summary, after = options[len(f["drafts"])]
        gates = check(f["repo"], after, f["rule"], f["line"])
        passed = all(g["passed"] for g in gates)
        repo = REPOS[f["repo"]]
        f["drafts"].append({"summary": summary, "diff": diff(repo["path"], repo["code"], after),
                            "gates": gates, "passed": passed})
        f["status"] = "ready for pull request" if passed else "draft blocked"
        self.log(AGENT, fid, f"Drafted a fix. {'All gates passed.' if passed else 'Blocked by the gates.'}")
        return self.view(fid)

    def open_pr(self, fid):
        f = self.get(fid)
        if f["status"] != "ready for pull request":
            raise Refused("Only a draft that passed every gate can become a pull request.")
        f["status"] = "pull request"
        self.log(AGENT, fid, f"Opened a pull request for {REPOS[f['repo']]['owner']} to review.")
        return self.view(fid)

    def review(self, fid, actor, approve, reason=""):
        f = self.get(fid)
        owner = REPOS[f["repo"]]["owner"]
        if actor != owner:
            self.log(actor, fid, "Merge refused: not the code owner.")
            scopes = " and ".join(AGENT_SCOPES)
            raise Refused(f"{actor} may only {scopes}. Merging needs {owner}." if actor == AGENT
                          else f"Only {owner} can merge this.")
        if f["status"] != "pull request":
            raise Refused("There is no open pull request.")
        if not approve and not reason.strip():
            raise Refused("Give a reason for rejecting.")
        f["status"] = "fixed" if approve else "rejected by owner"
        f["isolated"] = f["isolated"] and not approve
        self.log(actor, fid, "Approved and merged." if approve else f"Rejected: {reason.strip()[:200]}")
        return self.view(fid)

    def isolate(self, fid, on: bool):
        f = self.get(fid)
        if on:
            if f["priority"] != "P1" or f["due_in"] >= 0 or f["status"] == "fixed":
                raise Refused("Isolation is only for an overdue P1 finding that is still open.")
            f["isolated"] = True
            self.log("security on-call", fid, f"Isolated: {ISOLATION[f['rule']]}")
        else:
            if not f["isolated"]:
                raise Refused("Nothing is isolated.")
            f["isolated"] = False
            self.log("security on-call", fid, "Isolation lifted; service restored.")
        return self.view(fid)

    def metrics(self):
        fs = list(self.findings.values())
        drafts = [d for f in fs for d in f["drafts"]]
        fixed = [f for f in fs if f["status"] == "fixed"]
        rejected = sum(f["status"] == "rejected by owner" for f in fs)
        reviewed = len(fixed) + rejected
        blocked = {}
        for d in drafts:
            for g in d["gates"]:
                if not g["passed"] and not g["detail"].startswith("Not run"):
                    blocked[g["gate"]] = blocked.get(g["gate"], 0) + 1
        units = {}
        for f in fs:
            u = units.setdefault(REPOS[f["repo"]]["unit"], {"open": 0, "overdue": 0, "fixed": 0})
            if f["status"] == "fixed":
                u["fixed"] += 1
            else:
                u["open"] += 1
                u["overdue"] += f["due_in"] < 0
        return {
            "scanner_results": sum(len(r) for r in SCANNER_OUTPUT.values()), "findings": len(fs),
            "drafts": len(drafts), "drafts_passed": sum(d["passed"] for d in drafts), "blocked_by": blocked,
            "reviewed": reviewed, "accepted": len(fixed), "isolated": sum(f["isolated"] for f in fs),
            "mean_days_to_fix": round(sum(f["age"] for f in fixed) / len(fixed)) if fixed else None,
            "units": units,
        }
