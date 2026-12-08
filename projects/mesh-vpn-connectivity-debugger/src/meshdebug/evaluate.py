"""Offline eval: labelled log snippets, validator mutation cases, gate. Cases were written next to the rules, so
this is a regression guard, not a benchmark; the known misses below are real and shown on the page."""
from __future__ import annotations

import copy
from typing import Any

from . import artifacts as A
from .data import get
from .diagnose import CLASSES, diagnose

T = "2026-12-01T10:0{}:00Z host-a "


def _l(*msgs: str) -> str:
    return "\n".join(f"{T.format(i)}{m}" for i, m in enumerate(msgs))


def _leak(*vals: int) -> str:
    return "\n".join(f"2026-12-01T{10 + i:02d}:00:00Z host-a runtime: goroutines={v}" for i, v in enumerate(vals))


SAMPLES: list[tuple[str, str, str]] = [
    ("relay: relaying line", _l("magicsock: [AbC12] no direct path after 6 attempts; relaying via DERP(fra)"), "relay_fallback"),
    ("relay: repeated still-no-direct", _l("magicsock: [AbC12] still no direct path; relaying via DERP(nyc)",
                                           "magicsock: [AbC12] still no direct path; relaying via DERP(nyc)"), "relay_fallback"),
    ("relay: ping timeouts then relay", _l("magicsock: disco ping timeout", "magicsock: relaying via DERP(sfo)"), "relay_fallback"),
    ("udp: blocked", _l("magicsock: UDP blocked on this network", "magicsock: using DERP only"), "udp_blocked"),
    ("udp: no stun", _l("netcheck: no STUN response from any region"), "udp_blocked"),
    ("udp: stun timeout", _l("netcheck: STUN probe timed out (3/3)"), "udp_blocked"),
    ("acl: dropped", _l("netfilter: dropped by ACL: src=a(100.64.0.1) dst=b(100.64.0.2):443 proto=tcp"), "acl_deny"),
    ("acl: denied", _l("acl: denied tcp 100.64.0.9 -> 100.64.0.2:5432"), "acl_deny"),
    ("acl: policy denied", _l("peerapi: policy denied inbound from 100.64.0.9"), "acl_deny"),
    ("dns: nxdomain", _l("dns: lookup db.corp.ts.example: NXDOMAIN", "dns: lookup db.corp.ts.example: NXDOMAIN"), "dns"),
    ("dns: overwritten", _l("dns: resolver config was overwritten by dhclient"), "dns"),
    ("dns: resolv.conf", _l("dns: resolv.conf rewritten by another program; reverting"), "dns"),
    ("bug: goroutine leak", _leak(400, 900, 2100, 4400, 9000), "product_bug"),
    ("bug: panic", _l("meshd: panic: send on closed channel"), "product_bug"),
    ("bug: fatal error", _l("meshd: fatal error: concurrent map writes"), "product_bug"),
    ("healthy: direct path", _l("magicsock: [AbC12] direct path established 203.0.113.9:41641"), "healthy"),
    ("healthy: direct path 2", _l("magicsock: [XyZ99] direct path established 198.51.100.4:41641", "dns: resolved a -> 100.64.0.3"), "healthy"),
    ("trap: steady goroutines are not a leak", _leak(400, 410, 405, 412, 409), "inconclusive"),
    ("trap: unrelated noise", _l("netmon: link change: eth0 up", "meshd: config reloaded"), "inconclusive"),
    ("trap: leak and relay lines", _leak(300, 700, 1600, 3500) + "\n" + _l("magicsock: relaying via DERP(nyc)"), "product_bug"),
    ("trap: acl beats relay", _l("magicsock: relaying via DERP(nyc)", "netfilter: dropped by ACL: src=a(1.1.1.1) dst=b(2.2.2.2):22 proto=tcp"), "acl_deny"),
    ("miss: paraphrased DNS", _l("dns: name lookups for the mesh domain keep timing out"), "dns"),
    ("miss: paraphrased ACL", _l("peerapi: connection refused by access rules"), "acl_deny"),
]


def classify() -> dict[str, Any]:
    rows, wrong = [], []
    for name, log, truth in SAMPLES:
        got = diagnose(log)["cause"]
        rows.append({"case": name, "truth": truth, "got": got, "ok": got == truth})
        if got != truth:
            wrong.append({"case": name, "truth": truth, "got": got})
    per = {}
    for c in [*CLASSES, "healthy", "inconclusive"]:
        tp = sum(1 for r in rows if r["truth"] == c and r["got"] == c)
        fp = sum(1 for r in rows if r["truth"] != c and r["got"] == c)
        fn = sum(1 for r in rows if r["truth"] == c and r["got"] != c)
        per[c] = {"tp": tp, "fp": fp, "fn": fn, "precision": round(tp / (tp + fp), 2) if tp + fp else None,
                  "recall": round(tp / (tp + fn), 2) if tp + fn else None}
    return {"cases": len(rows), "accuracy": round(sum(r["ok"] for r in rows) / len(rows), 3), "per_class": per, "wrong": wrong}


def _relay_cases() -> list[tuple[str, bool, bool]]:
    case = get("harbor")
    diag = diagnose(A.case_log(case), case["netchecks"])
    base = A.build_relay_fix(case, diag)
    out = []

    def add(name: str, mut: dict[str, Any], expect: bool) -> None:
        fix = {**base, **mut}
        out.append((f"firewall: {name}", A.validate_relay_fix(case, diag, fix)["ready"], expect))

    add("generated fix", {}, True)
    add("TCP instead of UDP", {"proto": "tcp"}, False)
    add("port range", {"external_port": "41641-41650"}, False)
    add("wrong port", {"external_port": 51820, "internal_port": 51820}, False)
    add("external and internal ports differ", {"internal_port": 41700}, False)
    add("wrong LAN address", {"internal_ip": "192.168.10.99"}, False)
    add("site not behind a hard NAT", {"site_of": "unknown-host"}, False)
    return out


def _grant_cases() -> list[tuple[str, bool, bool]]:
    case = get("alder")
    base = A.build_acl_fix(case)
    out = []

    def add(name: str, grant: dict[str, Any], expect: bool) -> None:
        out.append((f"grant: {name}", A.validate_grant(case, grant)["ready"], expect))

    add("generated grant", base, True)
    add("group instead of user (also valid)", {"src": ["group:analytics"], "dst": ["tag:db"], "ports": [5432]}, True)
    add("wildcard source", {**base, "src": ["*"]}, False)
    add("wildcard ports", {**base, "ports": ["*"]}, False)
    add("opens port 22", {**base, "ports": [22, 5432]}, False)
    add("wrong port, flow still dropped", {**base, "ports": [8080]}, False)
    add("contractor included", {**base, "src": [*base["src"], "sam@contractor.example"]}, False)
    add("malformed", {"src": [], "dst": ["tag:db"], "ports": [5432]}, False)
    return out


def _bundle_cases() -> list[tuple[str, bool, bool]]:
    case = get("kestrel")
    out = []
    diag = diagnose(A.case_log(case, True), case["netchecks"])
    good = A.build_bundle(case, diag, True)

    def add(name: str, bundle: dict[str, Any], followup: bool, expect: bool) -> None:
        out.append((f"bundle: {name}", A.validate_bundle(case, bundle, followup)["ready"], expect))

    add("with the customer's baseline logs", good, True, True)
    d0 = diagnose(A.case_log(case, False), case["netchecks"])
    add("without a working-version baseline", A.build_bundle(case, d0, False), False, False)
    m = copy.deepcopy(good)
    m["evidence"][0]["line"] += " (edited)"
    add("evidence line not in the logs", m, True, False)
    m = copy.deepcopy(good)
    m["ticket"] = ""
    add("ticket link missing", m, True, False)
    m = copy.deepcopy(good)
    m["ruled_out"] = m["ruled_out"][:1]
    add("nothing ruled out", m, True, False)
    m = copy.deepcopy(good)
    m["proposed_team"] = ""
    add("no owning team", m, True, False)
    m = copy.deepcopy(good)
    m["evidence"][0]["node_id"] = "nUNKNOWN"
    add("node id not in the fleet", m, True, False)
    return out


def validators() -> dict[str, Any]:
    rows = [{"case": n, "ready": got, "expected": exp, "ok": got == exp}
            for n, got, exp in [*_relay_cases(), *_grant_cases(), *_bundle_cases()]]
    return {"cases": len(rows), "passed": sum(r["ok"] for r in rows), "rows": rows,
            "false_ready": sum(1 for r in rows if r["ready"] and not r["expected"])}


def customers() -> list[dict[str, Any]]:
    rows = []
    for cid, fu, want_kind, want_ready in (("harbor", False, "firewall change", True), ("alder", False, "access grant", True),
                                           ("kestrel", False, "engineering handoff", False),
                                           ("kestrel", True, "engineering handoff", True)):
        r = A.build(get(cid), fu)
        ok = r["kind"] == want_kind and r["validation"]["ready"] == want_ready
        rows.append({"customer": cid, "followup": fu, "cause": r["diagnosis"]["cause"], "ready": r["validation"]["ready"], "ok": ok})
    return rows


def run() -> dict[str, Any]:
    c, v, cu = classify(), validators(), customers()
    big = [k for k, x in c["per_class"].items() if x["tp"] + x["fn"] >= 3]
    gate = {
        "accuracy >= 0.85": c["accuracy"] >= 0.85,
        "recall >= 0.66 on every class with 3+ cases": all((c["per_class"][k]["recall"] or 0) >= 0.66 for k in big),
        "no artefact wrongly marked ready": v["false_ready"] == 0,
        "every validator case as expected": v["passed"] == v["cases"],
        "all three customers end as designed": all(r["ok"] for r in cu),
    }
    return {"classification": c, "validators": v, "customers": cu, "gate": gate, "gate_pass": all(gate.values()),
            "note": "Cases were written alongside the rules: a regression guard, not a benchmark. The two 'miss:' cases "
                    "are paraphrases the regex rules do not read; they are kept in the set on purpose."}


if __name__ == "__main__":
    import json
    print(json.dumps(run(), indent=1))
