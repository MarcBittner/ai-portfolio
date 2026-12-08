"""Every tool call goes through here: scope check, execution, audit record, result hash."""

import hashlib
import json

from analysis_mcp import tools
from analysis_mcp.audit import AuditLog
from analysis_mcp.auth import Principal, by_name


def result_hash(result: dict) -> str:
    return hashlib.sha256(json.dumps(result, sort_keys=True, default=str).encode()).hexdigest()[:16]


class Service:
    def __init__(self):
        self.audit = AuditLog()

    def call(self, p: Principal, tool: str, args: dict, via: str = "mcp") -> dict:
        spec = tools.TOOLS.get(tool)
        if spec is None:
            raise tools.ToolError(f"unknown tool {tool!r}", "args")
        if spec["scope"] not in p.scopes:
            self.audit.append(p.name, tool, "denied",
                              {"control": "scope", "needs": spec["scope"], "via": via})
            raise tools.ToolError(f"token lacks scope {spec['scope']}", "scope")
        try:
            result = tools.call(p, tool, args)
        except tools.ToolError as exc:
            self.audit.append(p.name, tool, "refused",
                              {"control": exc.kind, "args": args, "via": via, "error": str(exc)})
            raise
        h = result_hash(result)
        rec = self.audit.append(p.name, tool, "ok", {
            "args": args, "result_hash": h, "via": via,
            "pii_visible": "data:pii" in p.scopes, "replayable": tool != "publish_report"})
        return {**result, "run": {"seq": rec["seq"], "result_hash": h}}

    def replay(self, seq: int) -> dict:
        row = next((r for r in self.audit.rows(500) if r["seq"] == seq), None)
        if row is None or row["outcome"] != "ok":
            return {"ok": False, "error": "no successful call with that sequence number"}
        d = row["detail"]
        if not d.get("replayable"):
            return {"ok": False, "error": "calls with side effects are not replayed"}
        p = by_name(row["actor"])
        if p is None:
            return {"ok": False, "error": "principal no longer exists"}
        again = tools.call(p, row["action"], d["args"])
        h = result_hash(again)
        return {"ok": True, "seq": seq, "tool": row["action"], "recorded_hash": d["result_hash"],
                "replayed_hash": h, "identical": h == d["result_hash"]}
