"""Requirements to workstreams, owners, a dated plan and a sourced risk list. Pure keyword rules
over the customer's own text: every risk quotes the line it came from."""

from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Any

from .data import AS_OF

WORKSTREAMS: list[dict[str, Any]] = [
    {"tag": "legacy", "name": "Legacy export mapping", "owner": "Customer data team + FDE",
     "weeks": 3, "standard": "agency data dictionary", "after": [],
     "words": r"mainframe|export|registry|batch|cobol|oracle|postgres|records? come"},
    {"tag": "keys", "name": "Signing keys and certificates", "owner": "Customer PKI + FDE",
     "weeks": 2, "standard": "ISO 18013-5 9.1.3 / VCDM 2.0 securing", "after": [],
     "words": r"hsm|kms|signing|certificate|pki|key"},
    {"tag": "format", "name": "Credential format and claims", "owner": "FDE",
     "weeks": 3, "standard": "ISO 18013-5 / VCDM 2.0", "after": ["legacy"],
     "words": r"iso 18013|mobile driving|verifiable credential|w3c|credential as|issue .*licen[cs]e"},
    {"tag": "privacy", "name": "Selective disclosure and minimisation", "owner": "FDE + customer privacy office",
     "weeks": 2, "standard": "ISO 18013-5 7.2.5 / SD-JWT VC", "after": ["format"],
     "words": r"without showing|never|do not disclose|only their|over 21|minimi"},
    {"tag": "status", "name": "Revocation and status list", "owner": "FDE + customer operations",
     "weeks": 2, "standard": "W3C Bitstring Status List", "after": ["format"],
     "words": r"revoc|revoked|suspension|eligibility ends"},
    {"tag": "issuance", "name": "Issuance flow and wallet interop", "owner": "FDE + wallet partners",
     "weeks": 3, "standard": "OpenID4VCI", "after": ["format", "keys"],
     "words": r"openid4vci|offer|wallet|one-time code|issuance works"},
    {"tag": "verification", "name": "Verifier integration", "owner": "FDE + verifier partners",
     "weeks": 2, "standard": "VCDM 2.0 / ISO 18013-5 verification", "after": ["format"],
     "words": r"verifier|verify|offline|employers"},
]

RISKS: list[dict[str, str]] = [
    {"pat": r"mainframe|cobol|flat export|fixed-width", "risk": "Legacy dates and encodings are ambiguous; a silent day/month swap would put wrong dates into signed credentials",
     "mitigation": "Infer the date format from the records, reject ambiguous batches, add a reconciliation report", "level": "high"},
    {"pat": r"plain http|http;|terminates tls", "risk": "Wallets refuse issuer metadata served over http",
     "mitigation": "Terminate TLS at the issuer and serve metadata over https only", "level": "high"},
    {"pat": r"expires \d{4}-\d{2}-\d{2}", "risk": "A signing certificate that ends before the credentials do invalidates them early",
     "mitigation": "Rotate before issuance starts, or cap credential lifetime at certificate end", "level": "high"},
    {"pat": r"freeze", "risk": "A change freeze on the signing hardware blocks key ceremonies",
     "mitigation": "Schedule key generation before the freeze or use a software key in staging", "level": "medium"},
    {"pat": r"vpn|sandbox", "risk": "Partner wallet testing is slow when the sandbox is only reachable over VPN",
     "mitigation": "Expose a public staging issuer with synthetic data", "level": "medium"},
    {"pat": r"in person|county offices", "risk": "Identity proofing at 14 counters means issuance depends on staff training",
     "mitigation": "Pilot at two offices first, with a one-page counter script", "level": "medium"},
    {"pat": r"third-party apps|mixed verifier|third-party wallets", "risk": "Third-party wallets and verifiers differ in optional features",
     "mitigation": "Publish a conformance profile and test against two wallets per platform", "level": "medium"},
    {"pat": r"warn|rejected|refused", "risk": "Open warnings in the customer's own logs point to a failing integration",
     "mitigation": "Run the validator on the generated flow and fix each cause before the next wallet test", "level": "high"},
]


def tag_requirements(reqs: list[str]) -> list[dict[str, Any]]:
    out = []
    for i, text in enumerate(reqs, 1):
        tags = [w["tag"] for w in WORKSTREAMS if re.search(w["words"], text, re.I)]
        out.append({"id": f"R{i}", "text": text, "tags": tags})
    return out


def risks(c: dict[str, Any]) -> list[dict[str, str]]:
    sources = [("environment", n, t) for n, t in enumerate(c["environment"], 1)]
    sources += [("log", n, t) for n, t in enumerate(c["logs"], 1)]
    out, seen = [], set()
    for kind, n, text in sources:
        for r in RISKS:
            if r["risk"] in seen or not re.search(r["pat"], text, re.I):
                continue
            seen.add(r["risk"])
            out.append({"risk": r["risk"], "mitigation": r["mitigation"], "level": r["level"],
                        "source": f"{kind} line {n}", "quote": text})
    order = {"high": 0, "medium": 1}
    return sorted(out, key=lambda x: order[x["level"]])


def build_plan(c: dict[str, Any], start: date = AS_OF) -> dict[str, Any]:
    reqs = tag_requirements(c["requirements"])
    used = {t for r in reqs for t in r["tags"]}
    streams = [w for w in WORKSTREAMS if w["tag"] in used]
    done: dict[str, int] = {}
    plan = []
    for w in streams:
        begin = max((done[a] for a in w["after"] if a in done), default=0)
        done[w["tag"]] = begin + w["weeks"]
        plan.append({
            "workstream": w["name"], "owner": w["owner"], "standard": w["standard"],
            "start": (start + timedelta(weeks=begin)).isoformat(),
            "end": (start + timedelta(weeks=done[w["tag"]])).isoformat(), "weeks": w["weeks"],
            "requirements": [r["id"] for r in reqs if w["tag"] in r["tags"]],
        })
    return {"requirements": reqs, "workstreams": plan, "risks": risks(c),
            "total_weeks": max(done.values(), default=0),
            "untagged": [r["id"] for r in reqs if not r["tags"]]}
