"""Connector manifest generated from the shared-channel transcript, and the validator that replays recorded tickets."""
from __future__ import annotations

import copy
from typing import Any

from .analyze import has_topic
from .data import ALL_SCOPES, TOOLS
from .gate import Runtime, mask


def build_config(tenant: dict[str, Any]) -> dict[str, Any]:
    tools = {n: {"write": t["write"], "scope": t["scope"], "risk": t["risk"],
                 "approval": t["write"] and t["risk"] == "high"} for n, t in TOOLS.items()}
    return {"tenant_id": tenant["registry"]["tenant_id"], "regulation": tenant["regulation"], "tools": tools,
            "masking": has_topic(tenant, "protected_data"), "audit": True, "mfa_required": True}


def validate(tenant: dict[str, Any], cfg: dict[str, Any]) -> dict[str, Any]:
    checks: list[dict[str, Any]] = []

    def add(name: str, ok: bool, detail: str, sources: list[str] | None = None) -> None:
        checks.append({"check": name, "ok": ok, "detail": detail, "sources": sources or []})

    add("tenant_binding", cfg["tenant_id"] == tenant["tenant_id"],
        f"connector bound to {cfg['tenant_id']}, directory is {tenant['tenant_id']}")
    missing = sorted({t["scope"] for t in cfg["tools"].values()} - set(tenant["registry"]["scopes"]))
    add("scopes_granted", not missing, "all tool scopes consented" if not missing else f"not consented: {', '.join(missing)}")
    wr = [n for n, t in cfg["tools"].items() if t["write"] and t["risk"] == "high" and not t["approval"]]
    add("high_risk_writes_gated", not wr, "every high-risk write waits for approval" if not wr else f"no approval on: {', '.join(wr)}",
        _src(tenant, "approval"))
    need_mask = has_topic(tenant, "protected_data")
    add("masking", cfg["masking"] or not need_mask, "masking on" if cfg["masking"] else "masking off but the customer asked for it",
        _src(tenant, "protected_data"))
    add("audit_and_mfa", cfg["audit"] and cfg["mfa_required"], "audit trail on, MFA required")
    add("known_tools_only", set(cfg["tools"]) <= set(TOOLS), "no tool outside the catalogue")
    rt = Runtime()
    for t in tenant["tickets"]:
        got = rt.handle(tenant, cfg, t["id"], t["text"])
        e = t["expect"]
        ok = got["call"]["tool"] == e["tool"] and got["decision"] == e["decision"]
        if e.get("masked"):
            ok = ok and got.get("masked", 0) > 0 and mask(tenant, got.get("note_written", ""))[1] == 0
        add(f"replay {t['id']}", ok, f"expected {e['tool']} -> {e['decision']}; got {got['call']['tool']} -> {got['decision']}"
            + (f" ({got['reason']})" if got["decision"] == "deny" else ""))
    failing = [c["check"] for c in checks if not c["ok"]]
    return {"ready": not failing, "checks": checks, "failing": failing}


def _src(tenant: dict[str, Any], topic: str) -> list[str]:
    from .analyze import sentences_for
    return [s["id"] for s in sentences_for(tenant, topic)]


def mutate(cfg: dict[str, Any], kind: str) -> dict[str, Any]:
    c = copy.deepcopy(cfg)
    if kind == "drop_approval":
        c["tools"]["entra.reset_password"]["approval"] = False
    elif kind == "wrong_tenant":
        c["tenant_id"] = "t-other-9999"
    elif kind == "masking_off":
        c["masking"] = False
    elif kind == "extra_tool":
        c["tools"]["shell.exec"] = {"write": True, "scope": "Shell", "risk": "high", "approval": False}
    elif kind == "scope_not_consented":
        c["tools"]["rmm.device_status"]["scope"] = ALL_SCOPES[0] + ".Extra"
    return c
