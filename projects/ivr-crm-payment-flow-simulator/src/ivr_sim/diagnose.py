"""Classify a call trace plus the payment provider's charge export. Code decides; a model may only word the hand-off."""
from __future__ import annotations

import re
from typing import Any

from . import llm
from .data import CONTRACT

FIXES = {
    "token_expired": ("The CRM rejected the cached OAuth token (401 invalid_token).",
                      "On a 401, fetch a new client-credentials token once and replay the call; never loop. Check the token cache TTL against the provider's rotation."),
    "rate_limited": ("The API answered 429 Too Many Requests.",
                     "Honour Retry-After, cap the retries, and keep the total wait inside what a caller will tolerate on a phone line."),
    "duplicate_charge": ("The card was charged more than once for one payment: a timed-out request was retried without an idempotency key.",
                         "Send an idempotency key on every payment request and retry a timeout only with it; refund the extra charge."),
    "payment_timeout": ("The payment call timed out and was retried.",
                        "Correct as built: the idempotency key made the retry return the original charge instead of creating a second one."),
    "schema_drift": ("A response no longer carries a field the integration reads (the API version changed).",
                     "Validate required fields on every response, fail to an agent instead of defaulting to zero, and pin the API version in the request."),
    "id_format_mismatch": ("The CRM and billing systems write the same account id differently (leading zeros).",
                           "Normalise the account id in one mapping function and test it with padded, unpadded and non-numeric ids."),
}


def _api(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [e for e in events if e.get("kind") == "api" and e.get("op") != "oauth.token"]


def validate_log(events: Any, charges: Any) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    if not isinstance(events, list) or not events or len(events) > 200:
        raise ValueError("events must be a list of 1 to 200 rows")
    for e in events:
        if not isinstance(e, dict) or "seq" not in e or "kind" not in e:
            raise ValueError("each event needs seq and kind")
    if charges is not None and not isinstance(charges, list):
        raise ValueError("charges must be a list")
    return events, charges or []


def diagnose(events: list[dict[str, Any]], charges: list[dict[str, Any]]) -> dict[str, Any]:
    api = _api(events)
    found: dict[str, dict[str, Any]] = {}

    def add(code: str, sev: str, handled: bool, seqs: list[int]) -> None:
        meaning, fix = FIXES[code]
        found[code] = {"code": code, "severity": sev, "handled": handled, "meaning": meaning, "fix": fix, "evidence": sorted(seqs)}

    def later_ok(e: dict[str, Any]) -> bool:
        return any(x["op"] == e["op"] and x["seq"] > e["seq"] and 200 <= x["status"] < 300 for x in api)

    s401 = [e for e in api if e["status"] == 401]
    if s401:
        add("token_expired", "high", all(later_ok(e) for e in s401), [e["seq"] for e in s401])
    s429 = [e for e in api if e["status"] == 429]
    if s429:
        add("rate_limited", "medium", all(later_ok(e) for e in s429), [e["seq"] for e in s429])
    pay_to = [e for e in api if e["op"] == "payments.charge" and e["status"] == 0]
    by_acct: dict[str, int] = {}
    for c in charges:
        by_acct[c.get("account", "")] = by_acct.get(c.get("account", ""), 0) + 1
    if any(n > 1 for n in by_acct.values()):
        add("duplicate_charge", "high", False, [e["seq"] for e in api if e["op"] == "payments.charge"])
    elif pay_to:
        add("payment_timeout", "info", True, [e["seq"] for e in api if e["op"] == "payments.charge"])
    drift = []
    for e in api:
        need = CONTRACT.get(e["op"], [])
        if 200 <= e["status"] < 300 and any(f not in e.get("response", {}) for f in need):
            drift.append(e["seq"])
    for e in api:
        if "schema check failed" in (e.get("note") or ""):
            drift.append(e["seq"])
    if drift:
        safe = any("schema check failed" in (e.get("note") or "") for e in api)
        add("schema_drift", "high", safe, sorted(set(drift)))
    norm = [e["seq"] for e in api if "id normalised" in (e.get("note") or "")]
    padded = r"0\d+"
    miss = [e["seq"] for e in api if e["op"] == "billing.balance" and e["status"] == 404 and re.fullmatch(padded, str(e["request"].get("account", "")))]
    if norm or miss:
        add("id_format_mismatch", "medium", bool(norm), norm or miss)
    findings = sorted(found.values(), key=lambda f: ({"high": 0, "medium": 1, "info": 2}[f["severity"]], f["code"]))
    bad = [f for f in findings if not f["handled"]]
    verdict = bad[0]["code"] if bad else (findings[0]["code"] + " (handled)" if findings else "clean")
    return {"verdict": verdict, "findings": findings, "unhandled": len(bad),
            "summary": "No integration faults found." if not findings else
            f"{len(bad)} unhandled and {len(findings) - len(bad)} handled fault(s)."}


def narrate(res: dict[str, Any], visitor: str = "") -> dict[str, str]:
    """Customer-facing hand-off note: a model words it, and is rejected unless it cites a real event number."""
    findings = res["findings"]
    plain = " ".join(f"{f['meaning']} {f['fix']}" for f in findings[:2]) or res["summary"]
    if not findings:
        return {"text": plain, "source": llm.source_label(None)}
    seqs = {s for f in findings for s in f["evidence"]}
    prompt = ("Findings from a call trace (event numbers in brackets):\n" + "\n".join(
        f"- {f['code']} {'(handled)' if f['handled'] else '(UNHANDLED)'} [events {', '.join(map(str, f['evidence']))}]: {f['meaning']}"
        for f in findings[:3]) + "\nWrite two plain sentences for the customer's IT lead: what went wrong and the fix. Cite one event as #N.")
    reply = llm.chat("You write short, factual integration support notes.", prompt, visitor, max_tokens=120)
    if reply is None:
        return {"text": plain, "source": llm.source_label(None)}
    cited = {int(x) for x in re.findall(r"#(\d+)", reply.text)}
    if not cited or not cited <= seqs:
        return {"text": plain, "source": llm.source_label(reply, used_fallback=True)}
    return {"text": reply.text, "source": llm.source_label(reply)}
