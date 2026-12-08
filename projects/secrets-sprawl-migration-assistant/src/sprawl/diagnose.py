"""Failure signatures over secret-fetch logs, in a fixed priority order."""
from __future__ import annotations

import re
from typing import Any

from . import llm

SIGNATURES: list[tuple[str, str, str, str, str]] = [
    ("ip_blocked", r"\b403\b.*(ip address|trusted ip|not in the allow ?list|ip not allowed)",
     "The fetch comes from an address outside the identity's trusted IP list.",
     "Add the pipeline's egress range to the identity's trusted IPs, or run the fetch from a runner inside it.", "allowlist"),
    ("identity_expired", r"\b401\b.*(expired|invalid client secret|token revoked|invalid token)",
     "The machine identity's credential has expired or was rotated, so the login step fails before any read.",
     "Issue a new client secret for the identity and update the pipeline's bootstrap variable; set a calendar alert before its TTL.", "identity"),
    ("tls_trust", r"x509|certificate verify|unknown authority|tls handshake",
     "The runner does not trust the manager's TLS certificate.",
     "Install the issuing CA on the runner image or point the client at the correct custom CA bundle.", "certificate"),
    ("env_slug", r"\b404\b.*environment\s+['\"`]?[\w-]+['\"`]?\s+not found",
     "The pipeline asks for an environment slug the project does not have (for example production instead of prod).",
     "Use the project's exact environment slug in the pipeline config.", "environment"),
    ("scope_missing", r"\b403\b.*(no read permission|forbidden|not permitted|insufficient|access denied)",
     "The identity is logged in but has no read permission on the folder that holds these secrets.",
     "Grant the identity read on the folder (least privilege: this folder only), or move the pipeline step to an identity that already has it.", "scope"),
    ("path_missing", r"\b404\b.*(secret|path|folder).*not found",
     "The path exists in the pipeline but not in the project: the import skipped it or the name differs.",
     "Compare the pipeline's path with the import manifest and re-import the missing key.", "path"),
    ("rate_limited", r"\b429\b", "The pipeline is fetching faster than the identity's rate limit allows.",
     "Fetch once per job and cache in memory, or raise the limit for this identity.", "rate"),
    ("upstream", r"\b50[234]\b|timed? ?out",
     "The manager did not answer in time (upstream error or timeout).",
     "Retry with backoff; if it repeats, check the manager's status and the network route.", "upstream"),
]
NOTE_WORDS = {"scope": r"folder|least privilege|scope|permission", "identity": r"identity|client secret|expire",
              "allowlist": r"allow ?list|ip|egress", "certificate": r"certificate|tls|ca ", "environment": r"environment|slug|staging|production",
              "path": r"import|folder|path", "rate": r"rate|limit", "upstream": r"outage|timeout|down"}


def diagnose(log: str, notes: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    lines = [ln for ln in log.splitlines() if ln.strip()]
    bad = [(i + 1, ln) for i, ln in enumerate(lines) if re.search(r"\s([45]\d\d)\s", ln)]
    hits: dict[str, list[tuple[int, str]]] = {}
    for n, ln in bad:
        for cause, pat, *_ in SIGNATURES:
            if re.search(pat, ln, re.IGNORECASE):
                hits.setdefault(cause, []).append((n, ln))
                break
    base = {"lines": len(lines), "failures": len(bad)}
    if not bad:
        return {**base, "cause": "healthy", "meaning": "Every fetch succeeded.", "fix": "Nothing to change.",
                "also_seen": [], "evidence": [], "note": None, "affected": []}
    order = [s[0] for s in SIGNATURES]
    cause = next((k for k in order if k in hits), None)
    if cause is None:
        return {**base, "cause": "inconclusive", "meaning": "The failing lines match no known signature.",
                "fix": "Collect the identity's audit log and one full failing request, then compare with the manifest.",
                "also_seen": [], "evidence": [{"n": n, "line": ln} for n, ln in bad[:3]], "note": None, "affected": []}
    sig = next(s for s in SIGNATURES if s[0] == cause)
    ev = hits[cause]
    affected = sorted({m.group(1) + " in " + m.group(2) for _, ln in ev
                       if (m := re.search(r"/raw/([\w-]+)\?.*path=([\w/-]+)", ln))})
    return {**base, "cause": cause, "meaning": sig[2], "fix": sig[3], "also_seen": [k for k in order if k in hits and k != cause],
            "evidence": [{"n": n, "line": ln} for n, ln in ev[:4]], "affected": affected,
            "note": _note(notes or [], sig[4], ev[0][1])}


def _note(notes: list[dict[str, Any]], topic: str, first_line: str) -> dict[str, Any] | None:
    when, pat = first_line[:10], re.compile(NOTE_WORDS[topic], re.IGNORECASE)
    best: tuple[int, dict[str, Any], str] | None = None
    for n in notes:
        if n["date"] > when:
            continue
        for sent in re.split(r"(?<=[.!?])\s+", n["text"]):
            hits = len(pat.findall(sent))
            if hits and (best is None or hits > best[0]):
                best = (hits, n, sent)
    if best is None:
        return None
    return {"id": best[1]["id"], "date": best[1]["date"], "quote": best[2], "first_failure": first_line[:20]}


def narrate(res: dict[str, Any], visitor: str = "") -> dict[str, str]:
    base = f"{res['meaning']} {res['fix']}"
    if res["cause"] in ("healthy", "inconclusive"):
        return {"text": base, "source": llm.source_label(None)}
    reply = llm.chat("You are a solutions engineer. In two short sentences explain this failure to the customer's engineer.",
                     f"Cause: {res['cause']}. {res['meaning']} Affected: {', '.join(res['affected']) or 'n/a'}.",
                     visitor, max_tokens=90)
    key = {"scope_missing": r"permission|folder|read|access", "identity_expired": r"expire|rotat|secret|login",
           "ip_blocked": r"ip|address|allow", "env_slug": r"environment|slug", "tls_trust": r"certificate|tls|trust",
           "path_missing": r"path|import|missing", "rate_limited": r"rate|limit", "upstream": r"time|retry|upstream"}[res["cause"]]
    if reply and re.search(key, reply.text, re.IGNORECASE):
        return {"text": reply.text, "source": llm.source_label(reply)}
    return {"text": base, "source": llm.source_label(reply, used_fallback=bool(reply))}
