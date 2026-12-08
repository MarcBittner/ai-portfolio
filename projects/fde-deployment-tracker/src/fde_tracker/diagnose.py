"""Why are deliveries failing? Signatures over the webhook log, then a look for the call note that explains it."""
from __future__ import annotations

import re
from typing import Any

from . import llm
from .extract import extract_rules

SIGNATURES: list[tuple[str, re.Pattern[str]]] = [
    ("tls_expired", re.compile(r"certificate (has )?expired|x509|tls handshake", re.I)),
    ("secret_rotation", re.compile(r"\b401\b.*(signature|hmac)|(signature|hmac) mismatch", re.I)),
    ("region_mismatch", re.compile(r"region.*(mismatch|not permitted)|residency", re.I)),
    ("schema_drift", re.compile(r"\b(400|422)\b.*(missing required|unknown field|schema)", re.I)),
    ("ip_blocked", re.compile(r"\b403\b.*(ip|blocked)|connection (timed out|refused)", re.I)),
    ("rate_limited", re.compile(r"\b429\b|too many requests", re.I)),
    ("upstream_timeout", re.compile(r"\b(502|503|504)\b|gateway timeout", re.I)),
]
RELATED_TAG = {"secret_rotation": "secret_rotation", "ip_blocked": "ip_allowlist",
               "region_mismatch": "data_residency", "rate_limited": "rate_limit"}
MEANING = {
    "tls_expired": ("The customer's endpoint certificate has expired.",
                    "Ask the customer to renew the certificate; do not disable verification."),
    "secret_rotation": ("Deliveries are signed with a key the receiver no longer accepts.",
                        "Fetch the new signing secret, update the vault reference, "
                        "re-sign and replay the failed deliveries."),
    "region_mismatch": ("Requests are being served from a region the customer's rules do not allow.",
                        "Pin the deployment to the contracted region and replay."),
    "schema_drift": ("The payload no longer matches the agreed fields.",
                     "Get the new sample, add the renamed path as an alias in the mapping, re-validate."),
    "ip_blocked": ("The customer's firewall is refusing our egress address.",
                   "Send the current egress IPs and ask for the allowlist change."),
    "rate_limited": ("We are sending faster than the customer's limit.",
                     "Lower rate_limit_per_min below the customer's cap and add retry with backoff."),
    "upstream_timeout": ("The upstream is timing out.", "Check upstream health first; add retries with backoff."),
    "healthy": ("All recorded deliveries succeeded.", "Nothing to fix."),
    "inconclusive": ("No known failure signature in these lines.", "Collect a longer log or a failing request body."),
}
KEYWORD = {"tls_expired": "certificate", "secret_rotation": "signature", "region_mismatch": "region",
           "schema_drift": "schema", "ip_blocked": "firewall", "rate_limited": "rate",
           "upstream_timeout": "timeout"}
TS = re.compile(r"^(\d{4}-\d{2}-\d{2})")


def diagnose(log: str, notes: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    lines = [ln for ln in log.splitlines() if ln.strip()]
    hits: dict[str, list[dict[str, Any]]] = {}
    for n, ln in enumerate(lines, 1):
        for cause, rx in SIGNATURES:
            if rx.search(ln):
                hits.setdefault(cause, []).append({"n": n, "line": ln})
                break
    if hits:
        cause = next(c for c, _ in SIGNATURES if c in hits)
        evidence = hits[cause]
    elif lines and all(re.search(r"\s2\d\d\s", ln) for ln in lines):
        cause, evidence = "healthy", []
    else:
        cause, evidence = "inconclusive", []
    meaning, fix = MEANING[cause]
    out: dict[str, Any] = {"cause": cause, "meaning": meaning, "fix": fix, "evidence": evidence[:6],
                           "failures": len(evidence), "lines": len(lines),
                           "also_seen": [c for c, _ in SIGNATURES if c in hits and c != cause], "note": None}
    first = TS.match(evidence[0]["line"]) if evidence else None
    tag = RELATED_TAG.get(cause)
    if notes and tag and first:
        for it in extract_rules(notes):
            if it["tag"] == tag and it["date"] <= first.group(1):
                out["note"] = {"id": it["source"], "date": it["date"], "quote": it["quote"],
                               "first_failure": first.group(1)}
    return out


def narrate(res: dict[str, Any], visitor: str = "") -> dict[str, str]:
    base = f"{res['meaning']} {res['fix']}"
    if not llm.enabled() or res["cause"] in ("healthy", "inconclusive"):
        return {"text": base, "source": llm.source_label(None)}
    ev = "\n".join(e["line"] for e in res["evidence"][:3])
    reply = llm.chat("You help a forward-deployed engineer. In two sentences explain the failure and the fix. "
                     "Use only the facts given.", f"Cause: {res['cause']}\nMeaning: {res['meaning']}\nLog:\n{ev}",
                     visitor, 160)
    if reply and KEYWORD.get(res["cause"], "") in reply.text.lower():
        return {"text": reply.text, "source": llm.source_label(reply)}
    return {"text": base, "source": llm.source_label(reply, used_fallback=reply is not None)}
