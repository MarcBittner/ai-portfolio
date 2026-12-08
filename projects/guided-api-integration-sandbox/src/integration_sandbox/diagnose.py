"""Find delivery faults in a webhook delivery log. Rules decide; the model only words the result."""
from __future__ import annotations

import re
from collections import defaultdict
from typing import Any

from . import llm
from .data import SECRET
from .signing import sign

FIXES = {
    "stale_secret": ("The receiver rejects correctly signed webhooks: it is verifying with an old secret.",
                     "Update the receiver's signing secret to the current endpoint secret, then replay the "
                     "dead-lettered events."),
    "signature_mismatch": ("The signature does not match the body under the current secret, so the body was altered "
                           "or signed with another secret.",
                           "Verify against the raw request body (before JSON re-serialisation) and check any proxy "
                           "that rewrites payloads."),
    "duplicate_side_effect": ("One event caused its side effect more than once: the receiver is not idempotent.",
                              "De-duplicate on the event id before acting, and answer 200 quickly, doing the work "
                              "asynchronously so the sender's timeout does not trigger a retry."),
    "out_of_order": ("A late retry of an older event overwrote a newer status.",
                     "Never apply an event older than the stored one: compare the event sequence or timestamp, or "
                     "fetch the report by id when a webhook arrives."),
    "dead_letter": ("The sender gave up on some events after the last retry.",
                    "Fix the cause first, then ask Engineering to replay the events; escalate if the volume is large."),
    "transient_retry": ("Some deliveries needed a retry and then succeeded without side effects.",
                        "Expected behaviour. No action; keep the receiver idempotent."),
}
SEVERITY = {"stale_secret": "high", "signature_mismatch": "high", "duplicate_side_effect": "high",
            "out_of_order": "high", "dead_letter": "high", "transient_retry": "info"}
KEYWORD = {"stale_secret": ("secret",), "signature_mismatch": ("signature",),
           "duplicate_side_effect": ("duplicate", "idempot", "twice", "more than once"),
           "out_of_order": ("order", "older", "stale", "overwr"), "dead_letter": ("replay", "dead", "gave up"),
           "transient_retry": ("retry",)}
REQUIRED = {"event_id", "seq", "type", "report_id", "attempt", "at", "http_status", "sig_ok", "effect"}


def _ev(r: dict[str, Any]) -> dict[str, Any]:
    return {k: r.get(k) for k in ("event_id", "type", "attempt", "http_status", "effect")}


def validate_log(rows: Any) -> list[dict[str, Any]]:
    if not isinstance(rows, list) or len(rows) > 200:
        raise ValueError("log must be a JSON list of at most 200 delivery rows")
    for r in rows:
        if not isinstance(r, dict) or not r.keys() >= REQUIRED:
            raise ValueError(f"every row needs {sorted(REQUIRED)}")
    return rows


def diagnose(rows: list[dict[str, Any]]) -> dict[str, Any]:
    if not rows:
        return {"findings": [], "verdict": "inconclusive", "escalate": None, "summary": "No deliveries in the log."}
    by_event: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in rows:
        by_event[r["event_id"]].append(r)
    found: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for r in rows:
        if r["http_status"] == 401:
            body, header = r.get("body"), r.get("signature")
            if body is not None and header:
                m = re.match(r"t=(\d+)", header)
                valid = bool(m) and sign(SECRET, int(m[1]), body) == header
                found["stale_secret" if valid else "signature_mismatch"].append(r)
            else:
                found["stale_secret" if r["sig_ok"] == 0 else "signature_mismatch"].append(r)
    for evs in by_event.values():
        if sum(r["effect"] for r in evs) > 1:
            found["duplicate_side_effect"].extend(r for r in evs if r["effect"])
        if not any(200 <= r["http_status"] < 300 for r in evs) and len(evs) >= 4:
            found["dead_letter"].append(evs[-1])

    by_report: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in sorted(rows, key=lambda r: (r["at"], r["seq"])):
        if r["effect"] and 200 <= r["http_status"] < 300:
            by_report[r["report_id"]].append(r)
    for applied in by_report.values():
        top = 0
        for r in applied:
            if r["seq"] < top:
                found["out_of_order"].append(r)
            top = max(top, r["seq"])

    if not found and any(r["attempt"] > 1 for r in rows):
        found["transient_retry"] = [r for r in rows if r["attempt"] > 1][:3]

    findings = [{"code": c, "severity": SEVERITY[c], "meaning": FIXES[c][0], "fix": FIXES[c][1],
                 "evidence": [_ev(r) for r in found[c]][:6], "count": len(found[c])} for c in FIXES if c in found]
    high = [f for f in findings if f["severity"] == "high"]
    dead = next((f for f in findings if f["code"] == "dead_letter"), None)
    escalate = None
    if dead and dead["count"] >= 3:
        escalate = f"{dead['count']} events dead-lettered: replay needs Engineering and a senior architect's review."
    elif len(high) >= 2:
        escalate = "More than one independent fault: document and hand the combined case to a senior architect."
    summary = ("Clean: every event was delivered on the first attempt." if not findings else
               "; ".join(f"{f['code']} ({f['count']})" for f in findings))
    return {"findings": findings, "verdict": high[0]["code"] if high else ("healthy" if not findings else "retries_ok"),
            "escalate": escalate, "summary": summary}


def narrate(res: dict[str, Any], visitor: str = "") -> dict[str, str]:
    top = next((f for f in res["findings"] if f["severity"] == "high"), None)
    base = " ".join(f"{f['meaning']} {f['fix']}" for f in res["findings"][:2]) or res["summary"]
    if not top or not llm.enabled():
        return {"text": base, "source": llm.source_label(None)}
    ev = "; ".join(f"{e['event_id']} attempt {e['attempt']} http {e['http_status']}" for e in top["evidence"][:3])
    reply = llm.chat("You are a solutions architect writing to a customer's engineer. Two short sentences: what is "
                     "wrong and what to change. Use only the facts given.",
                     f"Fault: {top['code']}. {top['meaning']} Fix: {top['fix']} Evidence: {ev}", visitor, 110)
    if reply:
        cited = set(re.findall(r"evt_\d+", reply.text))
        known = {e["event_id"] for f in res["findings"] for e in f["evidence"]}
        if cited <= known and any(k in reply.text.lower() for k in KEYWORD[top["code"]]):
            return {"text": reply.text, "source": llm.source_label(reply)}
    return {"text": base, "source": llm.source_label(reply, used_fallback=reply is not None)}
