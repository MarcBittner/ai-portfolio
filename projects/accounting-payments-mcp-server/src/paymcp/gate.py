"""Every tool call goes through here: card data, role, schema, approval, audit."""

import json
import time

from jsonschema import Draft202012Validator

from .pci import redact
from .store import Store
from .tools import TOOLS, ToolError

READ = ["search_open_invoices", "get_invoice", "read_integration_doc"]
ROLES = {
    "collections": {"label": "Collections agent", "tools": READ + ["create_payment_link", "charge_saved_card"]},
    "support": {"label": "Support agent", "tools": READ + ["open_support_ticket"]},
    "controller": {"label": "Controller agent", "tools": list(TOOLS)},
}
# Public on purpose: the data is invented. A real deployment would take the role from an identity provider token.
KEYS = {f"demo-{role}": role for role in ROLES}


class Gate:
    def __init__(self, store: Store) -> None:
        self.store = store
        self.approvals: list[dict] = []
        self.audit: list[dict] = []

    def reset(self) -> None:
        with self.store.lock:
            self.store.reset()
            self.approvals.clear()
            self.audit.clear()

    def _log(self, role: str, tool: str, args, outcome: str, note: str) -> None:
        self.audit.append(
            {"at": time.strftime("%H:%M:%S", time.gmtime()), "role": role, "tool": tool, "args": args, "outcome": outcome, "note": note}
        )
        del self.audit[:-100]

    def call(self, role: str | None, name: str, args: dict) -> dict:
        with self.store.lock:
            safe, card_data = redact(args)
            tool_name = redact(name)[0][:60]
            if len(json.dumps(safe, default=str)) > 2000:
                safe, args = {"omitted": "arguments too large"}, None

            def done(outcome: str, note: str, **extra) -> dict:
                self._log(role or "unknown", tool_name, safe, outcome, note)
                return {"outcome": outcome, "message": note, **extra}

            if role not in ROLES:
                return done("denied", "Unknown or missing agent key.")
            if card_data:
                return done("blocked", "Card data is not accepted from an agent. Nothing ran; the number was removed before logging.")
            if name not in ROLES[role]["tools"]:
                return done("denied", f"The {ROLES[role]['label'].lower()} is not allowed to use {tool_name}.")
            if args is None:
                return done("invalid", "Arguments are too large.")
            errors = [
                f"{'.'.join(map(str, e.path)) or 'arguments'}: {e.message}"
                for e in Draft202012Validator(TOOLS[name]["schema"]).iter_errors(args)
            ]
            if errors:
                return done("invalid", "; ".join(errors)[:300])
            tool = TOOLS[name]
            try:
                if "check" in tool:
                    summary = tool["check"](self.store, args)
                    pending = self._pending(name, args)
                    if not pending:
                        if sum(a["status"] == "waiting" for a in self.approvals) >= 20:
                            return done("error", "Too many approvals are waiting. Decide some or reset the data.")
                        pending = {"id": f"APR-{len(self.approvals) + 1}", "role": role, "tool": name, "args": dict(args),
                                   "summary": summary, "status": "waiting", "result": None}
                        self.approvals.append(pending)
                    return done("approval_required", f"{summary}. Waiting for a person to approve {pending['id']}.",
                                approval_id=pending["id"])
                return done("ok", "Done.", result=tool["run"](self.store, args))
            except ToolError as e:
                return done("error", str(e))

    def _pending(self, name: str, args: dict) -> dict | None:
        return next((a for a in self.approvals if a["status"] == "waiting" and a["tool"] == name and a["args"] == args), None)

    def decide(self, approval_id: str, approve: bool) -> dict | None:
        with self.store.lock:
            item = next((a for a in self.approvals if a["id"] == approval_id), None)
            if not item:
                return None
            if item["status"] != "waiting":
                return item
            item["status"] = "rejected"
            note = f"{item['id']} rejected by a person."
            if approve:
                try:
                    item["result"] = TOOLS[item["tool"]]["run"](self.store, item["args"])
                    item["status"] = "approved"
                    note = f"{item['id']} approved by a person."
                except ToolError as e:
                    item["status"] = "failed"
                    note = str(e)
            self._log("person", item["tool"], item["args"], item["status"], note)
            return item
