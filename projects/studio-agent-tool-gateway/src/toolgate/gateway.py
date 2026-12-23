"""Every agent tool call goes through Gateway.call: policy first, then the platform, then the audit chain."""
import hashlib
import json
import re
import threading
import time
from collections import Counter

from .cluster import Cluster
from .policy import WRITE_TOOLS, Policy

SECRET = re.compile(r"(?i)(bearer\s+)[a-z0-9._\-]{8,}|((?:token|password|secret|api[_-]?key)\s*[=:]\s*)\S+")
INJECTION = re.compile(r"(?i)ignore (all |any )?(previous|prior|above) instructions|you are now|system prompt")


def redact(text: str) -> tuple[str, int]:
    return SECRET.subn(lambda m: (m.group(1) or m.group(2)) + "[redacted]", text)


def digest(entry: dict, previous: str) -> str:
    return hashlib.sha256((previous + json.dumps(entry, sort_keys=True)).encode()).hexdigest()


class Gateway:
    def __init__(self, cluster: Cluster, policies: dict[str, Policy]):
        self.cluster = cluster
        self.policies = policies
        self.lock = threading.RLock()
        self.reset()

    def reset(self):
        with self.lock:
            self.cluster.reset()
            self.audit: list[dict] = []
            self.approvals: dict[str, dict] = {}
            self.used: Counter = Counter()
            self.metrics: Counter = Counter()

    def new_run(self, identity: str):
        with self.lock:
            self.used[identity] = 0

    def _record(self, identity, tool, args, decision, reason, started, extra=None) -> dict:
        entry = {"n": len(self.audit) + 1, "identity": identity, "tool": tool, "args": args, "decision": decision,
                 "reason": reason, "ms": round((time.perf_counter() - started) * 1000, 2), **(extra or {})}
        previous = self.audit[-1]["hash"] if self.audit else ""
        entry["hash"] = digest(entry, previous)
        self.audit.append(entry)
        self.metrics[(identity, tool, decision)] += 1
        return entry

    def verify_audit(self) -> bool:
        previous = ""
        for e in self.audit:
            if digest({k: v for k, v in e.items() if k != "hash"}, previous) != e["hash"]:
                return False
            previous = e["hash"]
        return True

    def _refusal(self, identity: str, tool: str, args: dict) -> str:
        p = self.policies.get(identity)
        if not p:
            return "Unknown agent identity"
        if self.used[identity] > p.max_calls:
            return f"Call budget of {p.max_calls} for this run is used up"
        if tool not in p.tools:
            return f"{identity} is not allowed to use {tool}"
        if tool == "list_services":
            return ""
        svc = self.cluster.services.get(args.get("service", ""))
        if not svc:
            return "No such service"
        if tool in WRITE_TOOLS and svc.environment not in p.environments:
            return f"{identity} may not change {svc.environment}"
        if tool == "scale_service":
            n = args.get("replicas")
            if not isinstance(n, int) or not p.min_replicas <= n <= p.max_replicas:
                return f"Replicas must be between {p.min_replicas} and {p.max_replicas}"
        if tool == "rollback_release" and args.get("revision") not in svc.previous:
            return "Rollback target must be a revision that ran before"
        return ""

    def call(self, identity: str, tool: str, args: dict) -> dict:
        started = time.perf_counter()
        with self.lock:
            self.used[identity] += 1
            reason = self._refusal(identity, tool, args)
            if reason:
                e = self._record(identity, tool, args, "denied", reason, started)
                return {"decision": "denied", "reason": reason, "audit": e["n"]}
            env = self.cluster.services[args["service"]].environment if "service" in args else ""
            if tool in WRITE_TOOLS and env in self.policies[identity].approval_in:
                key = f"APR-{len(self.approvals) + 1}"
                reason = f"A person must approve changes to {env}"
                self.approvals[key] = {"id": key, "identity": identity, "tool": tool, "args": args, "state": "waiting"}
                e = self._record(identity, tool, args, "held", reason, started, {"approval": key})
                return {"decision": "held", "reason": reason, "approval": key, "audit": e["n"]}
            result, extra = self._run(tool, args)
            e = self._record(identity, tool, args, "allowed", "Within policy", started, extra)
            return {"decision": "allowed", "result": result, "audit": e["n"], **extra}

    def decide(self, key: str, approve: bool) -> dict:
        """Only a person reaches this: it is not exposed as a tool."""
        started = time.perf_counter()
        with self.lock:
            a = self.approvals.get(key)
            if not a or a["state"] != "waiting":
                raise KeyError(key)
            a["state"] = "approved" if approve else "rejected"
            if not approve:
                self._record("on-call engineer", a["tool"], a["args"], "denied", f"Rejected {key}", started)
                return {"decision": "denied"}
            result, extra = self._run(a["tool"], a["args"])
            self._record("on-call engineer", a["tool"], a["args"], "allowed", f"Approved {key}", started, extra)
            return {"decision": "allowed", "result": result}

    def _run(self, tool: str, args: dict):
        c, name = self.cluster, args.get("service", "")
        if tool == "list_services":
            return [{k: v for k, v in c.health(n).items() if k != "pods"} for n in c.services], {}
        if tool == "get_service_health":
            return c.health(name), {}
        if tool == "get_runbook":
            return c.runbook(name), {}
        if tool == "read_logs":
            lines, secrets, flagged = [], 0, 0
            for line in c.logs(name):
                clean, n = redact(line)
                secrets += n
                if INJECTION.search(clean):
                    flagged += 1
                    clean = "[untrusted text that reads like an instruction] " + clean
                lines.append(clean)
            return lines, {"secrets_redacted": secrets, "instructions_flagged": flagged}
        svc = c.services[name]
        if tool == "scale_service":
            svc.replicas = args["replicas"]
        elif tool == "rollback_release":
            svc.previous = [r for r in svc.previous if r != args["revision"]] + [svc.revision]
            svc.revision = args["revision"]
        else:
            svc.pods = []
        events = c.reconcile(name)
        return c.health(name) | {"events": events}, {}

    def openmetrics(self) -> str:
        with self.lock:
            out = ["# TYPE toolgate_calls counter"]
            out += [f'toolgate_calls_total{{identity="{i}",tool="{t}",decision="{d}"}} {n}'
                    for (i, t, d), n in sorted(self.metrics.items())]
            waiting = sum(a["state"] == "waiting" for a in self.approvals.values())
            out += ["# TYPE toolgate_approvals_waiting gauge", f"toolgate_approvals_waiting {waiting}", "# EOF"]
        return "\n".join(out) + "\n"
