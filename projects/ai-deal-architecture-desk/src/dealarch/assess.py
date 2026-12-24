"""Discovery notes to requirements, risk register, validation plan and reference architecture."""

from __future__ import annotations

import json
import re

from . import llm
from .data import CAPABILITIES

VERDICT = {
    "meets": "Meets",
    "configure": "Meets with configuration",
    "customer": "Customer builds part",
    "gap": "Gap",
    "confirm": "Confirm with product",
}


def sentences(notes: str) -> list[tuple[str, str]]:
    out = []
    for line in notes.splitlines():
        line = line.strip()
        if not line:
            continue
        m = re.match(r"^([A-Za-z][\w /-]{0,30}):\s*(.+)$", line)
        who, body = (m.group(1), m.group(2)) if m else ("Unattributed", line)
        out += [(who, s.strip()) for s in re.split(r"(?<=[.?!])\s+", body) if s.strip()]
    return out


def extract(notes: str) -> dict[str, list[tuple[str, str]]]:
    found: dict[str, list[tuple[str, str]]] = {}
    for who, s in sentences(notes):
        for key, cap in CAPABILITIES.items():
            if re.search(cap["pattern"], s, re.IGNORECASE):
                found.setdefault(key, []).append((who, s))
    return found


def _row(key: str, quotes: list[tuple[str, str]], source: str) -> dict:
    cap = CAPABILITIES[key]
    return {
        "key": key,
        "requirement": cap["label"],
        "asked_by": sorted({w for w, _ in quotes}),
        "quotes": [s for _, s in quotes],
        "status": cap["status"],
        "verdict": VERDICT[cap["status"]],
        "answer": cap["answer"],
        "test": cap["test"],
        "severity": cap["severity"],
        "found_by": source,
    }


def assess(notes: str) -> dict:
    found = extract(notes)
    rows = [_row(k, q, "rules") for k, q in found.items()]
    order = {"gap": 0, "confirm": 1, "customer": 2, "configure": 3, "meets": 4}
    rows.sort(key=lambda r: (order[r["status"]], r["severity"] != "High", r["requirement"]))
    unmatched = [
        {"who": w, "sentence": s} for w, s in sentences(notes) if not any(s == q for v in found.values() for _, q in v)
    ]
    blockers = [r["requirement"] for r in rows if r["status"] in ("gap", "confirm")]
    if not rows:
        verdict = "No requirement found yet. Keep asking."
    elif blockers:
        verdict = "Do not promise yet: resolve " + ", ".join(blockers).lower() + "."
    else:
        verdict = "Ready to propose a proof of concept."
    silent = [c["label"] for k, c in CAPABILITIES.items() if k not in found and c["severity"] == "High"]
    return {"verdict": verdict, "rows": rows, "unmatched": unmatched, "not_discussed": silent}


SYSTEM = (
    "You read sales discovery notes. For each sentence that states a customer requirement, map it to one key. "
    'Reply with JSON only: [{"key": "...", "quote": "exact sentence copied from the notes"}]. Keys: '
)


def model_read(notes: str, visitor: str = "") -> dict:
    """The model sees only sentences no rule matched; a proposal needs a known key and one of those verbatim."""
    matched = {s for v in extract(notes).values() for _, s in v}
    left = {s: w for w, s in sentences(notes) if s not in matched}
    if not left:
        return {"source": "rules already mapped every sentence", "added": [], "rejected": 0}
    try:
        reply = llm.chat(SYSTEM + ", ".join(CAPABILITIES), "\n".join(left), visitor=visitor, max_tokens=500)
    except llm.LimitReached:
        return {"source": "model limit reached, rules only", "added": [], "rejected": 0}
    if reply is None:
        return {"source": llm.source_label(reply), "added": [], "rejected": 0}
    try:
        items = json.loads(re.search(r"\[.*\]", reply.text, re.DOTALL).group(0))
    except (AttributeError, ValueError):
        return {"source": llm.source_label(reply, used_fallback=True), "added": [], "rejected": 0}
    added, rejected = {}, 0
    for it in items if isinstance(items, list) else []:
        key, quote = (it.get("key"), it.get("quote")) if isinstance(it, dict) else (None, None)
        if not isinstance(key, str) or key not in CAPABILITIES or not isinstance(quote, str) or quote not in left:
            rejected += 1
        else:
            added.setdefault(key, []).append((left[quote], quote))
    return {
        "source": llm.source_label(reply),
        "added": [_row(k, q, "model, check it") for k, q in added.items()],
        "rejected": rejected,
    }


def architecture(keys: set[str]) -> dict:
    nodes = [["people", "Sellers and managers"], ["platform", "Revenue AI platform"]]
    edges = [["people", "platform", "SSO" if "identity" in keys else "sign-in"]]
    if "assistants" in keys or "agent_permissions" in keys:
        nodes.append(["assistant", "Company AI assistant or agent"])
        edges.append(["assistant", "platform", "MCP, scoped per agent"])
    if "crm" in keys:
        nodes.append(["crm", "CRM"])
        edges.append(["platform", "crm", "two-way sync, writes approved" if "human_approval" in keys else "two-way sync"])
    if "warehouse" in keys:
        nodes.append(["warehouse", "Customer data platform"])
        edges.append(["platform", "warehouse", "API export, customer owned"])
    if "audit" in keys:
        nodes.append(["siem", "Customer SIEM"])
        edges.append(["platform", "siem", "activity events, customer owned"])
    boundary = [
        "The platform owns: capture of calls and email, revenue data, its own agents.",
        "The customer owns: identity, policy, approval rules, anything built from exported data.",
    ]
    if "custom_model" in keys:
        boundary.append("Outside the boundary: a customer-hosted model.")
    return {"nodes": nodes, "edges": edges, "boundary": boundary}
