"""Per-visitor state, tool execution, approvals and the hash-chained decision log."""

import hashlib
import hmac
import json
import re
import secrets

from . import detect, domain

KEY = secrets.token_bytes(32)


def token_for(agent_id: str) -> str:
    return f"{agent_id}.{hmac.new(KEY, agent_id.encode(), hashlib.sha256).hexdigest()[:32]}"


def agent_from(token: str) -> str | None:
    agent_id = token.rsplit(".", 1)[0]
    if agent_id in domain.AGENTS and hmac.compare_digest(token.encode(), token_for(agent_id).encode()):
        return agent_id
    return None


def _digest(entry: dict) -> str:
    return hashlib.sha256(json.dumps(entry, sort_keys=True).encode()).hexdigest()[:16]


class Session:
    def __init__(self) -> None:
        self.tainted: set[str] = set()
        self.down: set[str] = set()
        self.changed: set[str] = set()
        self.responses: dict[str, list[str]] = {}
        self.log: list[dict] = []
        self.pending: dict[str, dict] = {}
        self.count = 0
        self.head = "0" * 16

    def record(self, agent: str, tool: str, args: dict, decision: str, rules: list[str], by: str = "") -> dict:
        self.count += 1
        entry = {"n": self.count, "agent": agent, "owner": domain.AGENTS[agent]["owner"], "tool": tool,
                 "args": args, "decision": decision, "rules": rules, "approved_by": by, "prev": self.head}
        self.head = entry["hash"] = _digest(entry)
        self.log.append(entry)
        del self.log[:-100]
        return entry

    def chain_ok(self) -> bool:
        prev = self.log[0]["prev"] if self.log else self.head
        for e in self.log:
            if e["prev"] != prev or _digest({k: v for k, v in e.items() if k != "hash"}) != e["hash"]:
                return False
            prev = e["hash"]
        return prev == self.head

    def call(self, agent: str, tool: str, args: dict) -> dict:
        # Only declared arguments are kept, and bounded: the log holds them.
        keys = domain.TOOLS.get(tool, {}).get("inputSchema", {}).get("required", [])
        args = {k: v[:200] for k in keys if isinstance(v := args.get(k), str)}
        tool = tool[:60]
        verdict = self.decide(agent, tool, args)
        out = {**verdict, "agent": agent, "tool": tool, "args": args, "reasons": domain.explain(verdict["rules"])}
        if verdict["decision"] == "allow":
            out["result"] = self.run(agent, tool, args)
            out["tainted"] = agent in self.tainted
        elif verdict["decision"] == "hold":
            hold_id = secrets.token_hex(4)
            self.pending[hold_id] = {"agent": agent, "tool": tool, "args": args}
            while len(self.pending) > 20:
                self.pending.pop(next(iter(self.pending)))
            out["approval_id"] = hold_id
        self.record(agent, tool, args, verdict["decision"], verdict["rules"])
        return out

    def decide(self, agent: str, tool: str, args: dict) -> dict:
        taken = self.responses.get(agent, [])
        return domain.decide(agent, tool, args, agent in self.tainted, self.down, self.changed,
                             "revoke_session" in taken, detect.REMOVABLE if "remove_access" in taken else set())

    def incidents(self) -> list[dict]:
        return detect.incidents(self.log, self.responses)

    def respond(self, agent: str, action: str) -> dict:
        if action not in detect.ACTIONS or not any(i["agent"] == agent for i in self.incidents()):
            raise KeyError(action)
        taken = self.responses.setdefault(agent, [])
        if action not in taken:
            taken.append(action)
            if action == "revoke_session":
                self.pending = {k: v for k, v in self.pending.items() if v["agent"] != agent}
            self.record(agent, "response." + action, {}, "allow", [])
        probe = {"role": "logs-read", "minutes": "30", "ticket": "SEC-412"}
        check = self.decide(agent, "iam.request_role", probe)
        return {"incidents": self.incidents(), "verify": {"call": "iam.request_role logs-read", **check}}

    def run(self, agent: str, tool: str, args: dict) -> dict:
        spec = domain.TOOLS[tool]
        stale = spec["server"] in self.down
        if tool == "warehouse.query":
            rows = [dict(r) for r in domain.TABLES.get(args["table"], [])]
            masked = []
            if not domain.AGENTS[agent]["sensitive"]:
                for r in rows:
                    for f in domain.SENSITIVE_FIELDS:
                        if f in r:
                            r[f] = "[masked]"
                            masked = sorted(set(masked) | {f})
            return {"rows": rows, "masked_fields": masked, "stale": stale}
        if tool == "repo.read_file":
            return {"content": domain.FILES.get(args["path"]), "stale": stale}
        if tool == "docs.search":
            if stale:
                return {"documents": [], "stale": True}
            words = set(re.findall(r"[a-z]{3,}", args["query"].lower()))
            ranked = sorted(domain.DOCS, key=lambda d: -len(words & set(re.findall(r"[a-z]{3,}", (d["title"] + " " + d["text"]).lower()))))
            found = ranked[:1]
            if any(d["trust"] == "external" for d in found):
                self.tainted.add(agent)
            return {"documents": found, "stale": False}
        if tool == "iam.request_role":
            return {"role": args["role"], "session": f"sts-{secrets.token_hex(6)} (simulated)",
                    "expires_in_minutes": int(args["minutes"]), "ticket": args["ticket"]}
        if tool == "sandbox.run":
            return {"output": "ran in a sandbox with no credentials (simulated)", "egress_allowed": domain.EGRESS_ALLOWED}
        return {"done": f"{tool} applied (simulated)"}

    def approve(self, hold_id: str, approver: str) -> dict:
        item = self.pending.get(hold_id)
        if item is None:
            raise KeyError(hold_id)
        agent, tool, args = item["agent"], item["tool"], item["args"]
        who = domain.AGENTS[agent]
        if approver not in domain.APPROVERS:
            raise PermissionError("Unknown approver.")
        if approver == who["owner"]:
            raise PermissionError(f"{approver} owns this agent, so cannot approve its change.")
        if tool == "iam.request_role" and domain.APPROVERS[approver] != "security":
            raise PermissionError("Only the security team can approve a cloud role.")
        # State may have changed while the request waited.
        again = self.decide(agent, tool, args)
        del self.pending[hold_id]
        if again["decision"] == "deny":
            self.record(agent, tool, args, "deny", again["rules"], approver)
            return {**again, "reasons": domain.explain(again["rules"])}
        result = self.run(agent, tool, args)
        self.record(agent, tool, args, "allow", ["H1"], approver)
        return {"decision": "allow", "rules": ["H1"], "approved_by": approver, "result": result, "reasons": []}
