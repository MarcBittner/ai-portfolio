"""Package a validated, access-tested workflow as a reusable App Kit."""
from __future__ import annotations

from typing import Any

from .data import ACCOUNTS, SAMPLE_EVENTS, SPEC
from .tools import events_from_spec, spec_gaps, tools_from_spec


def build_kit(wf: dict[str, Any], access: list[dict[str, Any]], extra_gaps: list[dict[str, str]]) -> dict[str, Any]:
    used = {s["tool"] for s in wf["steps"]}
    tools = [t for t in tools_from_spec(SPEC) if t["name"] in used]
    return {
        "kit": {"name": wf["name"], "version": "0.1.0", "api": f"{SPEC['info']['title']} {SPEC['info']['version']}"},
        "workflow": wf,
        "mcp_tools": [{k: t[k] for k in ("name", "method", "path", "scope", "write")} for t in tools],
        "scopes_needed": sorted({t["scope"] for t in tools}),
        "trigger": {"event": wf["trigger"]["event"], "payload": events_from_spec(SPEC)[wf["trigger"]["event"]],
                    "sample": SAMPLE_EVENTS[wf["trigger"]["event"]]},
        "access_test": [{"account": a["account"], "expected": a["expected"], "got": a["got"], "ok": a["ok"]}
                        for a in access],
        "launch_ready": all(a["ok"] for a in access),
        "launch_checklist": [
            "Webhook signing secret set and rotated per customer",
            "App user sign-in configured with only the scopes above",
            "Second-account access test passes (see access_test)",
            "Product gaps sent to the API team (see gaps)",
        ],
        "gaps": [g for g in spec_gaps(SPEC) if any(g["id"].endswith(u) for u in used) or
                 g["id"].startswith("webhook")] + extra_gaps,
        "accounts_tested": {k: v["name"] for k, v in ACCOUNTS.items()},
    }
