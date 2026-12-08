"""Failure signatures over agent and gateway logs, in priority order, correlated to a discovery note."""
from __future__ import annotations

import re
from typing import Any

from . import llm
from .extract import extract, first

SIGS: list[tuple[str, re.Pattern[str], str, str, str | None]] = [
    ("untrusted_inspection_ca", re.compile(r"x509: certificate signed by unknown authority|unable to get local issuer",
                                           re.I),
     "Workspaces do not trust the CA of the TLS-inspecting proxy, so every call to the gateway fails verification.",
     "Add the corporate CA bundle to the workspace template (extra_ca_bundle), set SSL_CERT_FILE, rebuild the image. "
     "Then rotate the provider keys people used as a workaround.", "tls_inspect"),
    ("gateway_dns", re.compile(r"no such host|NXDOMAIN|could not resolve host", re.I),
     "The gateway name does not resolve from the workspace network.",
     "Publish the name in the private zone workspaces use, or add a conditional forwarder.", "split_dns"),
    ("identity_denied", re.compile(r"AccessDenied|AssumeRoleWithWebIdentity|AADSTS\d+", re.I),
     "The workspace identity cannot assume the role that reads the model credentials.",
     "Fix the trust policy so the workspace service account may assume the gateway role.", "idp"),
    ("oom", re.compile(r"OOMKilled|out of memory", re.I),
     "Workspace pods are killed for memory.", "Raise the workspace memory request and limit in the template.", None),
    ("approval_queue", re.compile(r"approval requested .* queued", re.I),
     "Agent actions wait in a single approver queue.",
     "Split approvals into tiers and add approvers; auto-approve branch-level actions.", "human_gate"),
]
DIRECT = re.compile(r"falling back to \w+_API_KEY from environment|api\.llm-provider\.example", re.I)


def diagnose(log: str, notes: list[dict[str, Any]]) -> dict[str, Any]:
    lines = [ln for ln in log.splitlines() if ln.strip()]
    hits: dict[str, list[dict[str, Any]]] = {}
    for n, ln in enumerate(lines, 1):
        for name, rx, *_ in SIGS:
            if rx.search(ln):
                hits.setdefault(name, []).append({"n": n, "line": ln})
    workaround = [{"n": n, "line": ln} for n, ln in enumerate(lines, 1) if DIRECT.search(ln)]
    if not hits:
        cause = "inconclusive" if lines else "empty"
        return {"cause": cause, "meaning": "No known failure signature in these lines.",
                "fix": "Paste more of the surrounding gateway and agent log.", "evidence": [], "also_seen": [],
                "workaround_lines": len(workaround), "note": None, "lines": len(lines)}
    name = next(s[0] for s in SIGS if s[0] in hits)
    _, _, meaning, fix, tag = next(s for s in SIGS if s[0] == name)
    facts = extract(notes)
    f = first(facts, tag) if tag else None
    return {"cause": name, "meaning": meaning, "fix": fix, "evidence": hits[name][:4],
            "also_seen": [k for k in hits if k != name], "workaround_lines": len(workaround),
            "note": {"id": f["note"], "quote": f["quote"]} if f else None, "lines": len(lines)}


def narrate(res: dict[str, Any], visitor: str = "") -> dict[str, str]:
    rule = f"{res['meaning']} {res['fix']}"
    reply = llm.chat("Explain to an engineering manager in one or two short sentences, no new facts.",
                     f"Cause: {res['cause']}. {res['meaning']} Fix: {res['fix']}", visitor, max_tokens=60)
    if reply is None:
        return {"text": rule, "source": llm.source_label(None)}
    words = {w for w in res["cause"].split("_") if len(w) > 3} | {"ca", "proxy", "dns", "approval", "memory", "role"}
    if not any(w in reply.text.lower() for w in words) or len(reply.text) > 500:
        return {"text": rule, "source": llm.source_label(None, used_fallback=True)}
    return {"text": reply.text, "source": llm.source_label(reply)}
