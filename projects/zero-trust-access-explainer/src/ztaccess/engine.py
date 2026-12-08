"""Deterministic core: policy generation, validation, replay, simulation, diagnosis, decision.

Nothing here calls a model. The validator reads the artefact text that the page shows, not the
in-memory object it was built from.
"""

from __future__ import annotations

import json
from collections import defaultdict

from .data import CRITERIA, POSTURE, SUPPORTED_PROTO


def generate(c: dict) -> str:
    policies = []
    for r in c["resources"]:
        require = {"mfa": True}
        if r["sensitivity"] == "high":
            require["device"] = list(POSTURE)
        policies.append({"id": f"allow-{r['id']}", "resource": r["id"], "groups": sorted(r["owners"]), "require": require})
    doc = {
        "version": 1,
        "default": "deny",
        "resources": [{"id": r["id"], "address": r["address"], "proto": r["proto"], "ports": r["ports"], "site": r["site"],
                       "sensitivity": r["sensitivity"]} for r in c["resources"]],
        "policies": policies,
    }
    return json.dumps(doc, indent=2)


def _device_ok(device: dict, need: list[str]) -> bool:
    return all(device.get(k) is True for k in need)


def _policy_for(doc: dict, rid: str) -> dict | None:
    return next((p for p in doc["policies"] if p["resource"] == rid), None)


def decide_access(doc: dict, user: dict, rid: str) -> tuple[bool, str]:
    p = _policy_for(doc, rid)
    if p is None or user["group"] not in p["groups"]:
        return False, "no_policy"
    need = p["require"].get("device", [])
    if need and not _device_ok(user["device"], need):
        return False, "posture"
    return True, "allowed"


def validate(c: dict, text: str) -> dict:
    checks = []

    def add(name: str, ok: bool, detail: str):
        checks.append({"name": name, "ok": ok, "detail": detail})

    try:
        doc = json.loads(text)
        shape = (doc.get("version") == 1 and isinstance(doc.get("policies"), list) and isinstance(doc.get("resources"), list)
                 and all({"id", "resource", "groups", "require"} <= p.keys() for p in doc["policies"]))
    except (ValueError, AttributeError):
        doc, shape = None, False
    add("schema", bool(shape), "parsed and has version, resources, policies" if shape else "not a valid policy document")
    if not shape:
        return {"checks": checks, "ready": False, "replay": None, "impact": None}

    add("default deny", doc.get("default") == "deny", f"default is {doc.get('default')!r}")
    rids = {r["id"] for r in c["resources"]}
    dir_groups = {u["group"] for u in c["users"]}
    bad_res = sorted({p["resource"] for p in doc["policies"]} - rids)
    bad_grp = sorted({g for p in doc["policies"] for g in p["groups"]} - dir_groups)
    add("references resolve", not bad_res and not bad_grp,
        "every policy names a known resource and a known directory group" if not (bad_res or bad_grp)
        else f"unknown resources {bad_res}, unknown groups {bad_grp}")
    covered = {p["resource"] for p in doc["policies"]}
    add("every resource has a policy", covered >= rids, f"{len(covered & rids)} of {len(rids)} resources covered")
    weak = [r["id"] for r in doc["resources"] if r["sensitivity"] == "high"
            and not (_policy_for(doc, r["id"]) or {"require": {}})["require"].get("device")]
    add("sensitive resources require device posture", not weak, "all high-sensitivity resources require a compliant device"
        if not weak else f"missing on {weak}")
    wide = [p["id"] for p in doc["policies"] if "*" in p["groups"]]
    add("no wildcard grants", not wide, "no policy grants to everyone" if not wide else f"wildcard in {wide}")

    rep = replay(c, doc)
    thr = c["preserved_threshold"]
    add("replay of observed access", rep["preserved"] >= thr,
        f"{rep['allowed']} of {rep['total']} observed sessions still allowed ({rep['preserved'] * 100:.1f}%, needs {thr * 100:.0f}%)")
    return {"checks": checks, "ready": all(x["ok"] for x in checks), "replay": rep, "impact": impact(c, doc)}


def replay(c: dict, doc: dict) -> dict:
    users = {u["id"]: u for u in c["users"]}
    total = allowed = 0
    blocked: dict[tuple[str, str, str], int] = defaultdict(int)
    for row in c["log"]:
        total += row["sessions"]
        ok, why = decide_access(doc, users[row["user"]], row["resource"])
        if ok:
            allowed += row["sessions"]
        else:
            blocked[(row["user"], row["resource"], why)] += row["sessions"]
    rows = sorted(({"user": u, "resource": r, "reason": w, "sessions": n} for (u, r, w), n in blocked.items()),
                  key=lambda x: (-x["sessions"], x["user"]))
    return {"total": total, "allowed": allowed, "preserved": allowed / total if total else 1.0, "blocked": rows}


def impact(c: dict, doc: dict) -> dict:
    users = c["users"]
    per = []
    after_pairs = 0
    for r in c["resources"]:
        n = sum(1 for u in users if decide_access(doc, u, r["id"])[0])
        after_pairs += n
        per.append({"resource": r["id"], "sensitivity": r["sensitivity"], "before": len(users), "after": n})
    before_pairs = len(users) * len(c["resources"])
    return {"users": len(users), "resources": len(c["resources"]), "before_pairs": before_pairs, "after_pairs": after_pairs,
            "reduction_pct": round(100 * (1 - after_pairs / before_pairs)) if before_pairs else 0, "per_resource": per}


def risks(c: dict, doc: dict) -> list[dict]:
    out = []
    rep = replay(c, doc)
    by_reason = defaultdict(list)
    for b in rep["blocked"]:
        by_reason[b["reason"]].append(b)
    if by_reason["no_policy"]:
        rows = by_reason["no_policy"]
        n = sum(b["sessions"] for b in rows)
        out.append({"severity": "medium", "text": f"{len({b['user'] for b in rows})} user(s) used a resource they have no policy for "
                    f"({n} sessions). Today's VPN allows it; the new policy would not.",
                    "source": "access log: " + ", ".join(f"{b['user']} -> {b['resource']} x{b['sessions']}" for b in rows[:4])})
    if by_reason["posture"]:
        rows = by_reason["posture"]
        out.append({"severity": "high", "text": f"{len(rows)} user(s) would lose a sensitive resource they use because their device fails posture.",
                    "source": "device inventory + access log: " + ", ".join(f"{b['user']} -> {b['resource']}" for b in rows[:4])})
    missing = [u["id"] for u in c["users"] if u["device"]["type"] == "laptop" and u["device"]["edr"] is None]
    if missing:
        out.append({"severity": "high", "text": f"{len(missing)} managed device(s) report no posture signal, so posture rules cannot be enforced for them.",
                    "source": "device inventory: " + ", ".join(missing[:4])})
    noedr = [u["id"] for u in c["users"] if u["device"]["edr"] is False]
    if noedr:
        out.append({"severity": "low", "text": f"{len(noedr)} device(s) run without endpoint protection. They keep access to standard resources only.",
                    "source": "device inventory: " + ", ".join(noedr[:4])})
    for site, s in sorted(c["sites"].items()):
        if s["connectors"] < 2:
            out.append({"severity": "medium", "text": f"Site {site} has a single connector, so a restart takes its resources offline.",
                        "source": f"site inventory: {site} connectors={s['connectors']}"})
    for r in c["resources"]:
        p = _policy_for(doc, r["id"])
        if r["sensitivity"] == "high" and p:
            n = sum(1 for u in c["users"] if u["group"] in p["groups"])
            if n > 12:
                out.append({"severity": "medium", "text": f"{r['id']} is sensitive and granted to {n} people. Consider a narrower group.",
                            "source": f"directory: groups {p['groups']}"})
    return out


FIXES = {
    "dns_unresolvable": "Add a conditional forwarder for the internal zone on the connector's resolver (or give the connector site a resolver that serves it).",
    "port_blocked": "Allow the connector subnet to reach the resource port on the host or segment firewall; the SYN is dropped before the host.",
    "service_not_listening": "The host answers but nothing listens on the port: start the service or correct the port in the resource definition.",
    "idp_group_mismatch": "Change the group name in the identity provider sync (or the policy) so the two spell it identically.",
    "protocol_unsupported": "Tunnel-based access carries TCP and UDP unicast only. Multicast discovery and ICMP monitoring stay on a local network or need another design.",
    "agentless_clients": "Shared kiosks cannot run the client. They need per-user devices or a separate access path outside this evaluation.",
    "posture_signal_missing": "Enable device-posture reporting from the endpoint management tool for these devices, then re-run.",
    "access_drift": "Ask the resource owners to approve or retire each unlisted user before cut-over; do not widen the group.",
}


def diagnose(c: dict, doc: dict | None = None) -> list[dict]:
    doc = doc or json.loads(generate(c))
    out = []
    dns = defaultdict(list)
    for rid, p in c["probes"].items():
        r = next(x for x in c["resources"] if x["id"] == rid)
        if p["dns"] == "nxdomain":
            dns[r["site"]].append((r, p))
        elif p["tcp"] == "timeout":
            out.append(_f("port_blocked", "high", [rid], [p["detail"]], f"fw:{rid}"))
        elif p["tcp"] == "refused":
            out.append(_f("service_not_listening", "high", [rid], [p["detail"]], None))
    for site, items in sorted(dns.items()):
        out.append(_f("dns_unresolvable", "high", [r["id"] for r, _ in items], [p["detail"] for _, p in items][:2], f"dns:{site}",
                      note=f"{len(items)} resource(s) at site {site} share one cause: the connector's resolver."))
    synced = set(c["idp_synced"])
    missing = sorted({g for p in doc["policies"] for g in p["groups"]} - synced)
    for g in missing:
        near = next((s for s in synced if s.lower() == g.lower()), None)
        out.append(_f("idp_group_mismatch", "high", [p["resource"] for p in doc["policies"] if g in p["groups"]],
                      [f"policy group {g!r} not in IdP sync; sync has {sorted(synced)[:6]}"], f"idp:{g}" if near else None))
    for r in c["resources"]:
        if r["proto"] not in SUPPORTED_PROTO:
            out.append(_f("protocol_unsupported", "critical", [r["id"]], [f"{r['id']} uses {r['proto']} on {r['address']}"], None))
    kiosks = [u["id"] for u in c["users"] if not u["device"]["client_supported"]]
    if kiosks:
        out.append(_f("agentless_clients", "critical", [], [f"{len(kiosks)} device(s) cannot run a client: {', '.join(kiosks[:4])}"], None))
    nosig = [u for u in c["users"] if u["device"]["client_supported"] and u["device"]["edr"] is None]
    high = {r["id"] for r in c["resources"] if r["sensitivity"] == "high"}
    if nosig and any(u["group"] in p["groups"] for p in doc["policies"] if p["resource"] in high for u in nosig):
        out.append(_f("posture_signal_missing", "high", sorted(high), [f"{len(nosig)} device(s) with no posture signal: {', '.join(u['id'] for u in nosig[:4])}"], None))
    rep = replay(c, doc)
    if rep["preserved"] < c["preserved_threshold"] and not any(b["reason"] == "posture" for b in rep["blocked"]):
        out.append(_f("access_drift", "medium", sorted({b["resource"] for b in rep["blocked"]}),
                      [f"{len(rep['blocked'])} user/resource pairs outside any policy carry {rep['total'] - rep['allowed']} of {rep['total']} sessions"], None))
    return out


def _f(cause: str, severity: str, resources: list[str], evidence: list[str], fix_id: str | None, note: str = "") -> dict:
    return {"cause": cause, "severity": severity, "resources": resources, "evidence": evidence, "fix": FIXES[cause],
            "fix_id": fix_id, "note": note}


def criteria(c: dict, doc: dict, findings: list[dict]) -> list[dict]:
    causes = {f["cause"] for f in findings}
    rep = replay(c, doc)
    evidence = {
        "preserved": (rep["preserved"] >= c["preserved_threshold"], f"{rep['preserved'] * 100:.1f}% of {rep['total']} observed sessions preserved (needs {c['preserved_threshold'] * 100:.0f}%)"),
        "reachable": (not ({"dns_unresolvable", "port_blocked", "service_not_listening"} & causes),
                      f"{sum(1 for p in c['probes'].values() if p['dns'] == 'ok' and p['tcp'] == 'ok')} of {len(c['probes'])} probed resources open from their connector"),
        "posture": ("posture_signal_missing" not in causes, "posture signal present for every user of a sensitive resource"
                    if "posture_signal_missing" not in causes else "some users of a sensitive resource report no posture signal"),
        "groups": ("idp_group_mismatch" not in causes, "all policy groups present in the sync" if "idp_group_mismatch" not in causes else "a policy group is missing from the sync"),
        "clients": ("agentless_clients" not in causes, f"{sum(1 for u in c['users'] if not u['device']['client_supported'])} of {len(c['users'])} devices cannot run the client"),
        "protocols": ("protocol_unsupported" not in causes, f"{sum(1 for r in c['resources'] if r['proto'] not in SUPPORTED_PROTO)} of {len(c['resources'])} resources use an unsupported protocol"),
    }
    return [{**k, "met": evidence[k["id"]][0], "evidence": evidence[k["id"]][1]} for k in CRITERIA]


def decide(crit: list[dict]) -> dict:
    breakers = [k for k in crit if k["deal_breaker"] and not k["met"]]
    unmet = [k for k in crit if not k["met"]]
    if breakers:
        return {"verdict": "disqualify_early", "why": "Written deal-breaker not met: " + "; ".join(k["text"] for k in breakers)}
    if unmet:
        return {"verdict": "proceed_after_fix", "why": "Fixable gap: " + "; ".join(k["text"] for k in unmet)}
    return {"verdict": "proceed", "why": "Every agreed criterion is met on the evidence."}


def full(c: dict) -> dict:
    text = generate(c)
    doc = json.loads(text)
    val = validate(c, text)
    findings = diagnose(c, doc)
    crit = criteria(c, doc, findings)
    dec = decide(crit)
    ready = val["ready"] and dec["verdict"] == "proceed"
    return {"artifact": text, "validation": val, "findings": findings, "criteria": crit, "decision": dec,
            "risks": risks(c, doc), "status": "ready" if ready else "blocked"}
