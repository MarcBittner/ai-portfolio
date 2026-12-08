"""From validator violations to causes, each with the evidence that supports it (record values and
the customer's own log lines) and a configuration patch that removes it."""

from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Any

from . import build
from .data import BASE_MAPPING

CAUSES: dict[str, dict[str, Any]] = {
    "meta.https": {"plain": "Serve the issuer over https.", "knob": "issuer_url", "cause": "The issuer is configured with a plain http URL", "log": r"http"},
    "offer.tx_code": {"plain": "Require a one-time code on the offer.", "knob": "tx_code", "cause": "The pre-authorized offer is sent without a one-time code", "log": r"tx_code"},
    "map.parse": {"plain": "Read the export dates as month/day/year.", "knob": "date_format", "cause": "The export's date format does not match the mapping", "log": r"time data|does not match format"},
    "status.present": {"plain": "Configure a revocation status list.", "knob": "status_list_url", "cause": "No status list URL is configured, so credentials cannot be revoked", "log": r"STATUS_LIST"},
    "vc.pii": {"plain": "Stop copying the social security number into the credential.", "knob": "include_ssn", "cause": "A sensitive identifier is copied from the legacy record into the credential", "log": r"ssn"},
    "key.cover": {"plain": "Replace the signing certificate with one that outlasts every credential.", "knob": "dsc_not_after", "cause": "The signing certificate ends before the credentials it signs", "log": r"certificate|expire"},
    "sig.alg": {"plain": "Sign with ES256.", "knob": "alg", "cause": "A signature algorithm outside the allowed set is configured", "log": r"alg|signed with"},
    "mdoc.digest": {"plain": "Use SHA-256 digests.", "knob": "digest_alg", "cause": "A weak digest algorithm is configured", "log": r"digest"},
    "mdoc.doctype": {"plain": "Correct the document type.", "knob": "doctype", "cause": "The mdoc docType is mistyped", "log": r"docType"},
    "mdoc.mso_validity": {"plain": "Shorten the credential validity.", "knob": "validity_days", "cause": "Credential validity exceeds the policy limit", "log": r"validity"},
    "vc.validity": {"plain": "Read the export dates in the right order.", "knob": "date_format", "cause": "Dates are read in the wrong order, so validFrom lands after validUntil", "log": r"time data|date"},
    "vc.expiry": {"plain": "Give every credential an expiry.", "knob": "validity_days", "cause": "Credentials are issued without an expiry", "log": r"expir"},
}


def _latest_end(c: dict[str, Any]) -> date:
    ends = []
    for r in c["records"]:
        try:
            ends.append(build.parse_date(r["expiry_date"], c["mapping"]["date_format"]))
        except ValueError:
            continue
    inferred = build.infer_date_format(c["records"])
    if inferred:
        ends = [build.parse_date(r["expiry_date"], inferred) for r in c["records"]]
    return max(ends, default=date(2030, 1, 1))


def _patch(knob: str, c: dict[str, Any]) -> Any:
    m = c["mapping"]
    if knob == "issuer_url":
        return m["issuer_url"].replace("http://", "https://", 1)
    if knob == "status_list_url":
        return m["issuer_url"].replace("http://", "https://", 1).rstrip("/") + "/status/1"
    if knob == "date_format":
        return build.infer_date_format(c["records"]) or BASE_MAPPING["date_format"]
    if knob == "dsc_not_after":
        return (_latest_end(c) + timedelta(days=30)).isoformat()
    if knob == "validity_days":
        return min(m["validity_days"], 365)
    return BASE_MAPPING[knob]


def _evidence(rule: str, group: list[dict[str, str]], c: dict[str, Any]) -> list[str]:
    ev = [f"{v['ref_id'] or 'flow'}: {v['path']}: {v['detail']}" for v in group[:4]]
    pat = CAUSES[rule]["log"]
    for n, line in enumerate(c["logs"], 1):
        if re.search(pat, line, re.I) and not line.endswith("ok") and " ok " not in line:
            ev.append(f"log line {n}: {line}")
    return ev


def _silent_swaps(c: dict[str, Any]) -> int:
    """Records that parse under the configured format but read differently under the inferred one."""
    want = build.infer_date_format(c["records"])
    have = c["mapping"]["date_format"]
    if not want or want == have:
        return 0
    n = 0
    for r in c["records"]:
        try:
            a = [build.parse_date(v, have) for k, v in r.items() if k.endswith("_date")]
        except ValueError:
            continue
        b = [build.parse_date(v, want) for k, v in r.items() if k.endswith("_date")]
        n += a != b
    return n


def diagnose(c: dict[str, Any], violations: list[dict[str, str]]) -> list[dict[str, Any]]:
    groups: dict[str, list[dict[str, str]]] = {}
    for v in violations:
        groups.setdefault(v["rule"], []).append(v)
    if "map.parse" in groups:
        groups.pop("vc.validity", None)
    out = []
    for rule, group in groups.items():
        meta = CAUSES.get(rule)
        if not meta:
            continue
        knob = meta["knob"]
        value = _patch(knob, c)
        extra = ""
        if rule == "map.parse":
            swaps = _silent_swaps(c)
            extra = (f" {swaps} more record(s) parse without error but read day and month "
                     "swapped, so they would have been signed with wrong dates." if swaps else "")
        out.append({
            "rule": rule, "cause": meta["cause"] + ".", "knob": knob, "was": c["mapping"][knob],
            "patch": {knob: value}, "count": len(group), "evidence": _evidence(rule, group, c),
            "note": extra.strip(),
            "fix": f"Set {knob} to {value!r}.", "plain": meta["plain"],
        })
    order = ["map.parse", "meta.https", "offer.tx_code", "vc.pii", "status.present", "key.cover"]
    return sorted(out, key=lambda x: order.index(x["rule"]) if x["rule"] in order else 99)
