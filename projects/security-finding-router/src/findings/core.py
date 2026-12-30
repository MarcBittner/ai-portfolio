"""Queue, normaliser, owner lookup, scoring, exceptions and the release gate. All data is made up."""

from collections import deque
from datetime import date, timedelta

START = date(2026, 12, 1)
MAX_TRIES = 3
SLA_DAYS = {"critical": 2, "high": 7, "medium": 30, "low": 90}
LEVELS = ["low", "medium", "high", "critical"]
MAX_EXCEPTION_DAYS = 90
MAX_FINDINGS = 200
MAX_AUDIT = 200
SECURITY_APPROVERS = ["sam.security", "noor.security"]

# repo -> service. The one place ownership is decided.
CATALOG = {
    "checkout-api": {"team": "payments", "internet": True, "personal_data": True},
    "chat-relay": {"team": "realtime", "internet": True, "personal_data": True},
    "thumbnail-worker": {"team": "media", "internet": False, "personal_data": False},
    "admin-console": {"team": "internal-tools", "internet": False, "personal_data": True},
}

# Each scanner speaks its own shape: (repo key, rule key, place key, level key, level map).
SOURCES = {
    "image-scan": ("repository", "cve", "package", "severity", {s.upper(): s for s in LEVELS}),
    "code-scan": ("repo", "check_id", "path", "level", {"error": "high", "warning": "medium", "note": "low"}),
    "secret-scan": ("project", "detector", "file", "confidence", {"verified": "critical", "unverified": "medium"}),
    "cloud-config": ("stack", "control", "resource", "risk", {"3": "high", "2": "medium", "1": "low"}),
}

SAMPLE_BATCH = [
    ("image-scan", {"repository": "checkout-api", "cve": "CVE-2026-0001", "package": "libtls", "severity": "HIGH"}),
    ("image-scan", {"repository": "checkout-api", "cve": "CVE-2026-0001", "package": "libtls", "severity": "HIGH"}),
    ("code-scan", {"repo": "chat-relay", "check_id": "sql-string-build", "path": "store/history.go", "level": "error"}),
    ("secret-scan", {"project": "admin-console", "detector": "cloud-access-key", "file": "deploy/.env",
                     "confidence": "verified"}),
    ("cloud-config", {"stack": "thumbnail-worker", "control": "bucket-public-read", "resource": "thumbs-bucket",
                      "risk": "2"}),
    ("image-scan", {"repository": "clip-exporter", "cve": "CVE-2026-0002", "package": "ffmpeg", "severity": "MEDIUM"}),
    ("code-scan", {"repo": "thumbnail-worker", "check_id": "weak-hash", "path": "cache/key.go", "level": "note"}),
]


class Problem(ValueError):
    def __init__(self, field: str, message: str):
        super().__init__(message)
        self.field = field


class Pipeline:
    def __init__(self):
        self.today = START
        self.queue: deque = deque()
        self.findings: dict[str, dict] = {}
        self.dead: list[dict] = []
        self.audit: list[dict] = []
        self.counts = {"received": 0, "new": 0, "duplicate": 0}
        self.repo_alias: dict[str, str] = {}

    def log(self, who: str, what: str):
        self.audit.append({"day": self.today.isoformat(), "who": who, "what": what})
        del self.audit[:-MAX_AUDIT]

    def publish(self, source: str, body: dict):
        if source not in SOURCES:
            raise Problem("source", f"Unknown scanner. Use one of: {', '.join(SOURCES)}.")
        repo_key, rule_key, place_key, level_key, levels = SOURCES[source]
        for key in (repo_key, rule_key, place_key, level_key):
            value = body.get(key)
            if not isinstance(value, str) or not value.strip() or len(value) > 120:
                raise Problem(key, f"{source} needs '{key}' as text of 1 to 120 characters.")
        if body[level_key] not in levels:
            raise Problem(level_key, f"'{level_key}' must be one of: {', '.join(levels)}.")
        if len(self.queue) + len(self.dead) + len(self.findings) >= MAX_FINDINGS:
            raise Problem("source", "This sandbox is full. Press Reset.")
        self.queue.append({"source": source, "body": {k: body[k] for k in (repo_key, rule_key, place_key, level_key)},
                           "tries": 0})
        self.counts["received"] += 1

    def drain(self) -> int:
        handled = 0
        while self.queue:
            message = self.queue.popleft()
            handled += 1
            try:
                self._handle(message)
            except LookupError as error:
                message["tries"] += 1
                if message["tries"] < MAX_TRIES:
                    self.queue.append(message)
                else:
                    self.dead.append(message | {"error": str(error.args[0])})
                    self.log("worker", f"parked after {MAX_TRIES} tries: {error.args[0]}")
        return handled

    def _repo(self, message: dict) -> str:
        repo = message["body"][SOURCES[message["source"]][0]]
        return self.repo_alias.get(repo, repo)

    def _handle(self, message: dict):
        repo_key, rule_key, place_key, level_key, levels = SOURCES[message["source"]]
        body = message["body"]
        repo = self._repo(message)
        service = CATALOG.get(repo)
        if service is None:
            raise LookupError(f"no owner for repository '{repo}'")
        key = f"{message['source']}:{repo}:{body[rule_key]}:{body[place_key]}"
        found = self.findings.get(key)
        if found and found["state"] != "fixed":
            found["seen"] += 1
            self.counts["duplicate"] += 1
            return
        base = levels[body[level_key]]
        step, reasons = LEVELS.index(base), [f"scanner says {base}"]
        if service["internet"]:
            step, reasons = step + 1, reasons + ["+1 reachable from the internet"]
        if service["personal_data"]:
            step, reasons = step + 1, reasons + ["+1 holds personal data (GDPR, CCPA)"]
        if not service["internet"] and not service["personal_data"]:
            step, reasons = step - 1, reasons + ["-1 internal, no personal data"]
        level = LEVELS[max(0, min(step, 3))]
        self.findings[key] = {
            "id": found["id"] if found else f"F-{len(self.findings) + 1}",
            "source": message["source"], "service": repo, "team": service["team"],
            "rule": body[rule_key], "place": body[place_key], "level": level, "reasons": reasons,
            "due": (self.today + timedelta(days=SLA_DAYS[level])).isoformat(),
            "state": "open", "seen": 1, "exception": None,
        }
        self.counts["new"] += 1
        self.log("worker", f"{self.findings[key]['id']} {level}, assigned to {service['team']}")

    def assign_repo(self, repo: str, service: str, who: str):
        if service not in CATALOG:
            raise Problem("service", f"Pick one of: {', '.join(CATALOG)}.")
        parked = [m for m in self.dead if m["body"][SOURCES[m["source"]][0]] == repo]
        if not parked:
            raise Problem("repo", f"Nothing is parked for '{repo}'.")
        self.repo_alias[repo] = service
        self.log(who, f"mapped repository {repo} to {service}; replaying {len(parked)}")
        for message in parked:
            self.dead.remove(message)
            self.queue.append({"source": message["source"], "body": message["body"], "tries": 0})
        self.drain()

    def get(self, finding_id: str) -> dict:
        for finding in self.findings.values():
            if finding["id"] == finding_id:
                return finding
        raise Problem("id", f"No finding {finding_id}.")

    def request_exception(self, finding_id: str, who: str, approver: str, reason: str, days: int):
        finding = self.get(finding_id)
        if finding["state"] != "open":
            raise Problem("id", f"{finding_id} is not open.")
        if len(reason.strip()) < 15:
            raise Problem("reason", "Say why in at least 15 characters.")
        if not 1 <= days <= MAX_EXCEPTION_DAYS:
            raise Problem("days", f"An exception lasts 1 to {MAX_EXCEPTION_DAYS} days.")
        if approver not in SECURITY_APPROVERS or approver == who:
            raise Problem("approver", "Someone on the security team, other than you, has to approve it.")
        until = (self.today + timedelta(days=days)).isoformat()
        finding["state"] = "excepted"
        finding["exception"] = {"by": who, "approver": approver, "reason": reason.strip(), "until": until}
        self.log(approver, f"accepted risk on {finding_id} until {until}, asked by {who}")

    def rescan(self, finding_id: str, still_there: bool):
        """A finding closes only when the scanner stops reporting it, never by a button that says 'fixed'."""
        finding = self.get(finding_id)
        if still_there:
            finding["state"] = "open" if finding["state"] == "fixed" else finding["state"]
            self.log("rescan", f"{finding_id} still reported, {finding['state']}")
        else:
            finding["state"] = "fixed"
            self.log("rescan", f"{finding_id} no longer reported, closed")

    def advance(self, days: int):
        self.today += timedelta(days=days)
        for finding in self.findings.values():
            exception = finding["exception"]
            if finding["state"] == "excepted" and exception["until"] < self.today.isoformat():
                finding["state"] = "open"
                self.log("clock", f"exception on {finding['id']} ran out, open again")

    def gate(self, service: str) -> dict:
        if service not in CATALOG:
            raise Problem("service", f"Pick one of: {', '.join(CATALOG)}.")
        today = self.today.isoformat()
        blocking = [
            {"id": f["id"],
             "why": f"{f['level']} {f['rule']}" + (f", overdue since {f['due']}" if f["due"] < today else "")}
            for f in self.findings.values()
            if f["service"] == service and f["state"] == "open" and (f["level"] == "critical" or f["due"] < today)
        ]
        waiting = sum(1 for m in self.queue if self._repo(m) == service)
        return {"service": service, "pass": not blocking and not waiting, "blocking": blocking, "unprocessed": waiting}

    def state(self) -> dict:
        order = sorted(self.findings.values(),
                       key=lambda f: (f["state"] != "open", -LEVELS.index(f["level"]), f["due"]))
        return {
            "today": self.today.isoformat(),
            "counts": self.counts | {"queued": len(self.queue), "parked": len(self.dead)},
            "findings": order,
            "parked": [{"source": m["source"], "repo": m["body"][SOURCES[m["source"]][0]], "error": m["error"],
                        "tries": m["tries"]} for m in self.dead],
            "audit": self.audit[::-1][:40],
            "services": CATALOG,
            "approvers": SECURITY_APPROVERS,
        }


def sample_pipeline() -> Pipeline:
    pipeline = Pipeline()
    for source, body in SAMPLE_BATCH:
        pipeline.publish(source, body)
    return pipeline
