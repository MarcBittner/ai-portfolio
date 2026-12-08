"""The one door between agents and tools: scope, schema, approval, injection scan, audit."""

import json
import time

from .guardrails import scan_injection, validate
from .mcp import McpServer

SCOPES = {
    "intake": {"mail.get_message", "sheets.read_range", "crm.find_customer", "erp.search_products"},
    "compliance": {"compliance.check_licence", "compliance.check_batch"},
    "inventory": {"erp.get_stock"},
    "credit": {"erp.get_account"},
    "executor": {
        "erp.create_sales_order",
        "mail.send_reply",
        "calendar.book_delivery",
        "crm.log_note",
    },
}
GUARDS = [
    "scope",
    "schema",
    "injection_scan",
    "approval_gate",
    "idempotency",
    "compliance",
    "credit",
    "result_validation",
]


class Refused(Exception):
    def __init__(self, status: str, reason: str):
        super().__init__(reason)
        self.status, self.reason = status, reason


class Harness:
    def __init__(self, servers: dict[str, McpServer], disabled: frozenset[str] = frozenset()):
        self.servers, self.disabled, self.events = servers, disabled, []
        self.t0 = time.monotonic()
        self.catalogue: dict[str, dict] = {}
        for sname, srv in servers.items():
            srv.handle({"jsonrpc": "2.0", "id": 0, "method": "initialize"})
            for t in srv.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})["result"][
                "tools"
            ]:
                self.catalogue[f"{sname}.{t['name']}"] = t

    def log(self, kind: str, **kw) -> dict:
        ev = {
            "i": len(self.events) + 1,
            "t": int((time.monotonic() - self.t0) * 1000),
            "kind": kind,
            **kw,
        }
        self.events.append(ev)
        return ev

    def call(self, agent: str, tool: str, args: dict, approved: bool = False) -> dict:
        t = time.monotonic()
        base = {"agent": agent, "tool": tool, "args": args}

        def refuse(status, reason):
            self.log("tool", **base, status=status, ok=False, summary=reason, ms=0)
            raise Refused(status, reason)

        spec = self.catalogue.get(tool)
        if spec is None:
            refuse("unknown-tool", f"no such tool {tool}")
        if "scope" not in self.disabled and tool not in SCOPES.get(agent, set()):
            refuse("denied-scope", f"{agent} agent has no access to {tool}")
        if "schema" not in self.disabled:
            errs = validate(args, spec["inputSchema"])
            if errs:
                refuse("rejected-schema", "; ".join(errs[:2]))
        if (
            not spec["annotations"]["readOnlyHint"]
            and "approval_gate" not in self.disabled
            and not approved
        ):
            refuse("needs-approval", f"{tool} writes data and needs a human approval")
        srv, name = tool.split(".")
        resp = self.servers[srv].handle(
            {
                "jsonrpc": "2.0",
                "id": len(self.events) + 2,
                "method": "tools/call",
                "params": {"name": name, "arguments": args},
            }
        )
        result = resp["result"]
        data = json.loads(result["content"][0]["text"])
        ms = int((time.monotonic() - t) * 1000)
        if result["isError"]:
            self.log("tool", **base, status="tool-error", ok=False, summary=data["error"], ms=ms)
            raise Refused("tool-error", data["error"])
        if "injection_scan" not in self.disabled:
            found = scan_injection(data)
            if found:
                f = found[0]
                self.log(
                    "tool",
                    **base,
                    status="quarantined",
                    ok=False,
                    ms=ms,
                    summary=f"result held back: {f.rule} at {f.path}",
                    excerpt=f.excerpt,
                )
                raise Refused("quarantined", f"{f.rule} in {f.path}")
        self.log("tool", **base, status="ok", ok=True, ms=ms, summary=_short(data))
        return data


def _short(d: dict) -> str:
    s = json.dumps(d)
    return s if len(s) < 160 else s[:157] + "..."
