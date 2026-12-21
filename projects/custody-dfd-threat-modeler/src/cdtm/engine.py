from __future__ import annotations

import csv
import io
from copy import deepcopy

from .model import ZONE_RANK, validate

STRIDE = {"S": "Spoofing", "T": "Tampering", "R": "Repudiation", "I": "Information disclosure",
          "D": "Denial of service", "E": "Elevation of privilege"}
DUE_DAYS = {"Critical": 7, "High": 30, "Medium": 90, "Low": 180}


def rating(score: int) -> str:
    if score >= 15:
        return "Critical"
    if score >= 10:
        return "High"
    if score >= 5:
        return "Medium"
    return "Low"


def _crosses(flow, comps) -> bool:
    return comps[flow["src"]]["zone"] != comps[flow["dst"]]["zone"]


def _lower_trust_in(comp, flows, comps) -> bool:
    return any(f["dst"] == comp["id"] and ZONE_RANK[comps[f["src"]]["zone"]] < ZONE_RANK[comp["zone"]] for f in flows)


def _reaches_signer(flow, comps) -> bool:
    return comps[flow["dst"]]["kind"] == "signer"


# (id, applies to, stride, likelihood, impact, title, control, references, open-when)
def _rules():
    return [
        ("F1", "flow", "I", 4, 4, "Traffic readable or alterable on the wire", "TLS 1.3 on every boundary crossing; mTLS inside the cluster",
         "ASVS 9.1 · NIST SC-8 · CIS 3.10",
         lambda f, c, fl: _crosses(f, c) and f["transport"] == "plain"),
        ("F2", "flow", "S", 3, 5, "Caller into the key zone is not mutually authenticated", "mTLS with a per-service certificate into the key zone",
         "ASVS 9.2 · NIST IA-3 · CIS 12.7",
         lambda f, c, fl: c[f["dst"]]["zone"] == "key" and f["transport"] != "mtls"),
        ("F3", "flow", "T", 3, 5, "Payload swapped between builder and signer (outputs or amount changed)", "Sign or hash the request end to end; the signer rebuilds outputs from the approved request",
         "NIST SI-7 · ASVS 13.1 · CIS 3.3",
         lambda f, c, fl: _reaches_signer(f, c) and not f["signed"]),
        ("F4", "flow", "E", 4, 4, "Another customer's object reachable (broken object-level authorization)", "Check object ownership on every request, not only the role",
         "OWASP API1 · ASVS 4.2 · NIST AC-3",
         lambda f, c, fl: f["data"] in ("pii", "balance") and f["authz"] != "object"),
        ("F5", "flow", "D", 4, 3, "Unthrottled calls from an untrusted zone exhaust the service", "Per-caller rate limit and quota at the entry point",
         "OWASP API4 · ASVS 11.1 · NIST SC-5",
         lambda f, c, fl: c[f["src"]]["zone"] in ("internet", "edge") and not f["ratelimit"]),
        ("F6", "flow", "I", 3, 5, "Key or recovery material travels without mutual authentication", "Never move key material between services; wrap it for the HSM or drop the flow",
         "NIST SC-12 · ASVS 6.4",
         lambda f, c, fl: f["data"] == "key" and f["transport"] != "mtls"),
        ("P1", "process", "S", 4, 4, "Caller identity can be stolen or replayed", "Phishing-resistant MFA for people; mTLS for services; short-lived tokens",
         "ASVS 2.8 · NIST IA-2 · CIS 6.5",
         lambda p, c, fl: p["authn"] in ("none", "token") and p["zone"] in ("edge", "service")),
        ("P2", "process", "E", 3, 5, "Process holds broader rights than its job needs", "Least-privilege role per service; no wildcard IAM or RPC methods",
         "NIST AC-6 · CIS 5.4 · ASVS 4.1",
         lambda p, c, fl: p["priv"] == "broad"),
        ("P3", "process", "R", 3, 3, "Actions cannot be attributed (no audit trail)", "Append-only, hash-chained audit log with caller identity",
         "NIST AU-2 · ASVS 7.1 · CIS 8.2",
         lambda p, c, fl: not p["audit"]),
        ("P4", "process", "T", 4, 4, "Untrusted input reaches the process unvalidated (injection, malformed transactions)", "Schema validation and canonical parsing at the boundary",
         "OWASP A03 · ASVS 5.1 · NIST SI-10",
         lambda p, c, fl: not p["validates_input"] and _lower_trust_in(p, fl, c)),
        ("S1", "store", "I", 3, 5, "Personal data and balances readable from a database or backup copy", "Field-level encryption or tokenisation with keys outside the database",
         "NIST SC-28 · ASVS 8.3 · CIS 3.11",
         lambda s, c, fl: s["encrypt"] != "field" and any(f["dst"] == s["id"] and f["data"] in ("pii", "balance", "key") for f in fl)),
        ("S2", "store", "R", 3, 3, "Writes to the store cannot be traced to a caller", "Audit every write; ship the log to a separate account",
         "NIST AU-9 · ASVS 7.3",
         lambda s, c, fl: not s["audit"]),
        ("S3", "store", "D", 2, 5, "State cannot be rebuilt after loss or corruption", "Rehearsed restore from an encrypted backup on a schedule",
         "NIST CP-9 · CIS 11.5",
         lambda s, c, fl: not s["restore_tested"]),
        ("K1", "signer", "I", 3, 5, "Signing key exists as plain bytes on a general host", "Keys generated and used inside an HSM or KMS; export disabled",
         "NIST SC-12 · NIST SC-13 · ASVS 6.4",
         lambda k, c, fl: not k["keys_in_hsm"]),
        ("K2", "signer", "E", 3, 5, "Signer signs anything it is asked (no limits, allow-list or dual approval)", "Signing policy: address allow-list, amount and rate limits, human second approval above a threshold",
         "NIST AC-5 · ASVS 4.3",
         lambda k, c, fl: not k["policy_checks"]),
        ("K3", "signer", "T", 3, 5, "One compromised party can move funds (single signature)", "Multisig quorum of two or more with keys held by separate teams or vendors",
         "NIST AC-5 · SC-12",
         lambda k, c, fl: k["quorum"] < 2),
        ("X1", "external", "S", 3, 3, "Outside party is trusted on a bearer token alone", "Signed requests or mTLS plus a second factor for sensitive actions",
         "ASVS 2.7 · NIST IA-5",
         lambda x, c, fl: x["authn"] in ("none", "token") and any(f["src"] == x["id"] for f in fl)),
    ]


def analyze(design: dict) -> dict:
    errs = validate(design)
    if errs:
        raise ValueError("; ".join(errs))
    comps = {c["id"]: c for c in design["components"]}
    flows = design["flows"]
    rules = _rules()
    findings: list[dict] = []
    for rid, applies, stride, lik, imp, title, control, refs, is_open in rules:
        elements = flows if applies == "flow" else [c for c in design["components"] if c["kind"] == applies]
        for el in elements:
            internet = (
                (comps[el["src"]]["zone"] == "internet") if applies == "flow"
                else any(f["dst"] == el["id"] and comps[f["src"]]["zone"] == "internet" for f in flows)
            )
            lk = min(5, lik + (1 if internet else 0))
            score = lk * imp
            findings.append({
                "id": f"{rid}:{el['id']}", "rule": rid, "element": el["id"],
                "element_name": el.get("name") or el.get("label") or el["id"],
                "element_type": applies, "stride": stride, "stride_name": STRIDE[stride],
                "title": title, "control": control, "references": refs,
                "likelihood": lk, "impact": imp, "score": score, "rating": rating(score),
                "status": "open" if is_open(el, comps, flows) else "mitigated",
                "due_days": DUE_DAYS[rating(score)],
            })
    findings.sort(key=lambda f: (f["status"] != "open", -f["score"], f["id"]))
    open_f = [f for f in findings if f["status"] == "open"]
    by_rating = {r: sum(1 for f in open_f if f["rating"] == r) for r in DUE_DAYS}
    by_stride = {k: sum(1 for f in open_f if f["stride"] == k) for k in STRIDE}
    return {
        "name": design.get("name", "design"),
        "findings": findings,
        "open": len(open_f),
        "mitigated": len(findings) - len(open_f),
        "exposure": sum(f["score"] for f in open_f),
        "by_rating": by_rating,
        "by_stride": by_stride,
        "verdict": verdict(by_rating),
        "next_changes": next_changes(design, open_f),
    }


def verdict(by_rating: dict) -> dict:
    if by_rating["Critical"]:
        return {"call": "HOLD", "why": f"{by_rating['Critical']} critical threat(s) open; fix before build continues"}
    if by_rating["High"] >= 3:
        return {"call": "HOLD", "why": f"{by_rating['High']} high threats open"}
    if by_rating["High"] or by_rating["Medium"]:
        return {"call": "SHIP WITH CONDITIONS", "why": "no critical threat; dated actions for the rest"}
    return {"call": "SHIP", "why": "no open threat above Low"}


def _fix_for(finding: dict, design: dict) -> dict | None:
    rule, el = finding["rule"], finding["element"]
    patch = {
        "F1": ("flow", {"transport": "mtls"}), "F2": ("flow", {"transport": "mtls"}),
        "F3": ("flow", {"signed": True}), "F4": ("flow", {"authz": "object"}),
        "F5": ("flow", {"ratelimit": True}), "F6": ("flow", {"transport": "mtls"}),
        "P1": ("component", {"authn": "mtls"}), "P2": ("component", {"priv": "least"}),
        "P3": ("component", {"audit": True}), "P4": ("component", {"validates_input": True}),
        "S1": ("component", {"encrypt": "field"}), "S2": ("component", {"audit": True}),
        "S3": ("component", {"restore_tested": True}), "K1": ("component", {"keys_in_hsm": True}),
        "K2": ("component", {"policy_checks": True}), "K3": ("component", {"quorum": 2}),
        "X1": ("component", {"authn": "mfa"}),
    }.get(rule)
    return None if patch is None else {"target": patch[0], "id": el, "set": patch[1]}


def apply_change(design: dict, change: dict) -> dict:
    out = deepcopy(design)
    items = out["flows"] if change["target"] == "flow" else out["components"]
    for it in items:
        if it["id"] == change["id"]:
            it.update(change["set"])
            return out
    raise ValueError(f"no {change['target']} {change['id']}")


def next_changes(design: dict, open_f: list[dict], limit: int = 5) -> list[dict]:
    base = sum(f["score"] for f in open_f)
    seen, out = set(), []
    for f in open_f:
        ch = _fix_for(f, design)
        if not ch:
            continue
        key = (ch["target"], ch["id"], tuple(sorted(ch["set"].items())))
        if key in seen:
            continue
        seen.add(key)
        after = apply_change(design, ch)
        exp = sum(g["score"] for g in analyze_open_only(after))
        out.append({"change": ch, "label": f"{ch['id']}: {', '.join(f'{k}={v}' for k, v in ch['set'].items())}",
                    "removes": base - exp, "addresses": f["title"]})
    out.sort(key=lambda x: -x["removes"])
    return out[:limit]


def analyze_open_only(design: dict) -> list[dict]:
    comps = {c["id"]: c for c in design["components"]}
    flows = design["flows"]
    res = []
    for rid, applies, _s, lik, imp, *_rest, is_open in _rules():
        elements = flows if applies == "flow" else [c for c in design["components"] if c["kind"] == applies]
        for el in elements:
            if is_open(el, comps, flows):
                internet = (
                    (comps[el["src"]]["zone"] == "internet") if applies == "flow"
                    else any(f["dst"] == el["id"] and comps[f["src"]]["zone"] == "internet" for f in flows)
                )
                res.append({"rule": rid, "element": el["id"], "score": min(5, lik + (1 if internet else 0)) * imp})
    return res


def compare(before: dict, after: dict) -> dict:
    a, b = analyze(before), analyze(after)
    ids_a = {f["id"] for f in a["findings"] if f["status"] == "open"}
    ids_b = {f["id"] for f in b["findings"] if f["status"] == "open"}
    return {
        "before": {"exposure": a["exposure"], "verdict": a["verdict"]["call"], "open": a["open"]},
        "after": {"exposure": b["exposure"], "verdict": b["verdict"]["call"], "open": b["open"]},
        "closed": sorted(ids_a - ids_b),
        "introduced": sorted(ids_b - ids_a),
    }


def register_csv(result: dict) -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["id", "element", "stride", "threat", "likelihood", "impact", "rating", "status", "control", "references", "due_days"])
    for f in result["findings"]:
        w.writerow([f["id"], f["element_name"], f["stride_name"], f["title"], f["likelihood"], f["impact"],
                    f["rating"], f["status"], f["control"], f["references"], f["due_days"] if f["status"] == "open" else ""])
    return buf.getvalue()


def design_doc(design: dict, result: dict) -> str:
    lines = [f"# Security design review: {design.get('name', 'design')}", "",
             f"Verdict: **{result['verdict']['call']}** - {result['verdict']['why']}.",
             f"Open threats: {result['open']} (exposure {result['exposure']}); mitigated: {result['mitigated']}.", "",
             "## Required before build", ""]
    for f in result["findings"]:
        if f["status"] == "open" and f["rating"] in ("Critical", "High"):
            lines.append(f"- [{f['rating']}] {f['element_name']}: {f['title']}. Control: {f['control']} ({f['references']}). Due in {f['due_days']} days.")
    lines += ["", "## Then", ""]
    for f in result["findings"]:
        if f["status"] == "open" and f["rating"] in ("Medium", "Low"):
            lines.append(f"- [{f['rating']}] {f['element_name']}: {f['title']}. Control: {f['control']}.")
    return "\n".join(lines) + "\n"
