"""Artefacts the debugger proposes, and the deterministic validators that gate each one.

Nothing is marked ready unless every check passes. Each check carries the log line numbers it relied on."""
from __future__ import annotations

import math
import re
from typing import Any

from .diagnose import diagnose, parse_lines

DROP = re.compile(r"dropped by ACL: src=(\S+?)\([\d.]+\) dst=(\S+?)\([\d.]+\):(\d+)")


def _chk(name: str, ok: bool, detail: str, sources: list[int] | None = None) -> dict[str, Any]:
    return {"check": name, "ok": bool(ok), "detail": detail, "sources": sources or []}


def _result(checks: list[dict[str, Any]]) -> dict[str, Any]:
    failing = [c["check"] for c in checks if not c["ok"]]
    return {"ready": not failing, "failing": failing, "checks": checks}


def _node(case: dict[str, Any], name: str) -> dict[str, Any] | None:
    return next((n for n in case["nodes"] if n["name"] == name), None)


def case_log(case: dict[str, Any], followup: bool = False) -> str:
    logs = list(case["logs"]) + (list(case["followup"]["logs"]) if followup and case.get("followup") else [])
    return "\n".join(logs)


def build_relay_fix(case: dict[str, Any], diag: dict[str, Any]) -> dict[str, Any]:
    hard = [k for k, v in diag["netcheck"].items() if v["nat"] == "hard"] or [case["nodes"][0]["name"]]
    node = _node(case, hard[0]) or case["nodes"][0]
    log = case_log(case)
    m = re.search(rf"{re.escape(node['name'])} magicsock: listening on 0\.0\.0\.0:(\d+) \(udp\)", log)
    port = int(m.group(1)) if m else 41641
    return {"type": "static_port_forward", "site_of": node["name"], "proto": "udp", "external_port": port,
            "internal_ip": node["ip"], "internal_port": port,
            "verify": f"mesh ping {[n['name'] for n in case['nodes'] if n is not node][0]}  (expect a direct address)"}


def validate_relay_fix(case: dict[str, Any], diag: dict[str, Any], fix: dict[str, Any]) -> dict[str, Any]:
    lines = parse_lines(case_log(case))
    node = _node(case, str(fix.get("site_of")))
    listen = next((ln for ln in lines if node and ln["node"] == node["name"] and "listening on" in ln["msg"]), None)
    local = next((ln for ln in lines if node and ln["node"] == node["name"] and f"{node['ip']}:" in ln["msg"]
                  and "(local)" in ln["msg"]), None)
    hard = [k for k, v in diag["netcheck"].items() if v["nat"] == "hard"]
    port_ok = isinstance(fix.get("external_port"), int) and not isinstance(fix.get("external_port"), bool)
    return _result([
        _chk("cause is relay fallback", diag["cause"] == "relay_fallback", f"diagnosis: {diag['cause']}"),
        _chk("protocol is UDP", fix.get("proto") == "udp", f"proto {fix.get('proto')!r}; WireGuard uses UDP"),
        _chk("one port, not a range", port_ok, f"external_port {fix.get('external_port')!r}"),
        _chk("port is the one the daemon listens on",
             bool(listen) and port_ok and f":{fix['external_port']} " in listen["msg"] + " "
             and fix.get("internal_port") == fix.get("external_port"),
             f"log says: {listen['msg'] if listen else 'no listening line for that node'}", [listen["n"]] if listen else []),
        _chk("forwards to the node's real LAN address",
             bool(local) and fix.get("internal_ip") == (node or {}).get("ip"),
             f"{fix.get('internal_ip')} vs the node's own (local) endpoint line", [local["n"]] if local else []),
        _chk("the forwarded side is one of the hard-NAT sites", (fix.get("site_of") in hard) if hard else True,
             f"hard NAT on: {', '.join(hard) or 'not measured'}"),
    ])


def identities(case: dict[str, Any], node: dict[str, Any]) -> set[str]:
    groups = case["acl"]["groups"]
    return {node["user"], node["name"], *node["tags"], *[g for g, members in groups.items() if node["user"] in members]}


def allowed(case: dict[str, Any], grants: list[dict[str, Any]], src: str, dst: str, port: int) -> bool:
    s, d = _node(case, src), _node(case, dst)
    if not s or not d:
        return False
    si, di = identities(case, s), identities(case, d)
    return any(
        (("*" in g["src"]) or si & set(g["src"])) and (("*" in g["dst"]) or di & set(g["dst"]))
        and ("*" in g["ports"] or port in g["ports"])
        for g in grants)


def dropped_flows(case: dict[str, Any]) -> list[dict[str, Any]]:
    seen: dict[tuple[str, str, int], list[int]] = {}
    for ln in parse_lines(case_log(case)):
        m = DROP.search(ln["msg"])
        if m:
            seen.setdefault((m.group(1), m.group(2), int(m.group(3))), []).append(ln["n"])
    return [{"src": s, "dst": d, "port": p, "lines": ns} for (s, d, p), ns in seen.items()]


def build_acl_fix(case: dict[str, Any]) -> dict[str, Any]:
    flows = dropped_flows(case)
    src_names = sorted({f["src"] for f in flows})
    srcs = [(_node(case, name) or {}).get("user", name) for name in src_names]
    dsts = sorted({t for f in flows for t in (_node(case, f["dst"]) or {}).get("tags", [f["dst"]])[:1]})
    return {"src": sorted(set(srcs)), "dst": dsts, "ports": sorted({f["port"] for f in flows})}


def validate_grant(case: dict[str, Any], grant: dict[str, Any]) -> dict[str, Any]:
    shape = (all(isinstance(grant.get(k), list) and grant[k] for k in ("src", "dst", "ports"))
             and all(isinstance(p, int) and not isinstance(p, bool) and 0 < p < 65536 or p == "*"
                     for p in grant.get("ports", [])))
    if not shape:
        return _result([_chk("grant is well formed", False, "needs non-empty src, dst and integer ports")])
    base = case["acl"]["grants"]
    after = [*base, grant]
    flows = dropped_flows(case)
    missing = [f for f in flows if not allowed(case, after, f["src"], f["dst"], f["port"])]
    broken = [m for m in case["must_deny"] if allowed(case, after, m["src"], m["dst"], m["port"])]
    wild = [x for k in ("src", "dst", "ports") for x in grant[k] if x == "*"]
    probe = [22, 5432, 443, 3389]
    new = [f"{s['name']} -> {d['name']}:{p}" for s in case["nodes"] for d in case["nodes"] for p in probe
           if s is not d and allowed(case, after, s["name"], d["name"], p) and not allowed(case, base, s["name"], d["name"], p)]
    res = _result([
        _chk("grant is well formed", True, "src, dst and ports present"),
        _chk("no wildcard in the grant", not wild, "uses *" if wild else "src, dst and ports are all named"),
        _chk("every dropped flow in the logs is now allowed", not missing,
             "; ".join(f"{m['src']} -> {m['dst']}:{m['port']} still denied" for m in missing)
             or f"{len(flows)} dropped flow(s) allowed", [n for f in flows for n in f["lines"]]),
        _chk("every protected flow is still denied", not broken,
             "; ".join(f"{b['src']} -> {b['dst']}:{b['port']} would be ALLOWED ({b['why']})" for b in broken)
             or f"{len(case['must_deny'])} protected flow(s) stay denied"),
    ])
    return res | {"also_gains": [x for x in new if x not in {f"{f['src']} -> {f['dst']}:{f['port']}" for f in flows}]}


TEAM_BY_FRAME = {"relayconn.": "relay client (DERP) team", "netstack.": "subnet routing team"}


def build_bundle(case: dict[str, Any], diag: dict[str, Any], followup: bool) -> dict[str, Any]:
    lines = parse_lines(case_log(case, followup))
    ids = {n["name"]: n["id"] for n in case["nodes"]}
    growth = diag["growth"] or {"leaking": {}, "steady": {}}
    evidence = []
    for info in growth["leaking"].values():
        for n, _ in (info["first"], info["last"]):
            evidence.append(next(x for x in lines if x["n"] == n))
    evidence += [ln for ln in lines if re.search(r"oom-killer", ln["msg"])][:2]
    evidence = [{"n": e["n"], "ts": e["ts"], "node": e["node"], "node_id": ids.get(e["node"]), "line": e["line"]}
                for e in evidence]
    bad_nodes = set(growth["leaking"])
    steady_nodes = set(growth["steady"])
    versions: dict[str, dict[str, Any]] = {}
    for n in case["nodes"]:
        v = versions.setdefault(n["version"], {"version": n["version"], "nodes": [], "status": "no evidence"})
        v["nodes"].append(n["name"])
        if n["name"] in bad_nodes:
            v["status"] = "bad"
        elif n["name"] in steady_nodes and v["status"] != "bad":
            v["status"] = "ok"
    bad_versions = {v["version"] for v in versions.values() if v["status"] == "bad"}
    affected = [n["name"] for n in case["nodes"] if n["version"] in bad_versions and n["role"] == "subnet-router"]
    rate = None
    if bad_nodes:
        node = sorted(bad_nodes)[0]
        (n0, g0), (n1, g1) = growth["leaking"][node]["first"], growth["leaking"][node]["last"]
        t0 = next(x for x in lines if x["n"] == n0)["ts"]
        t1 = next(x for x in lines if x["n"] == n1)["ts"]
        hours = max(1, int(t1[11:13]) - int(t0[11:13]))
        rate = round(math.pow(g1 / g0, 1 / hours), 2)
    pp = case.get("pprof")
    top = max(pp["stacks"], key=lambda s: s["count"]) if pp else None
    team = next((t for p, t in TEAM_BY_FRAME.items() if top and top["frame"].startswith(p)), "") if top else ""
    old_version = next((n["version"] for n in case["nodes"] if n["version"] not in bad_versions), "the old version")
    first_ok = next((v for v in versions.values() if v["status"] == "ok"), None)
    return {
        "ticket": case["ticket"],
        "summary": f"{len(affected)} of {sum(1 for n in case['nodes'] if n['role'] == 'subnet-router')} subnet routers "
                   f"on {', '.join(sorted(bad_versions)) or '?'} grow goroutines without bound and are OOM-killed",
        "reproduce": [f"Run meshd {', '.join(sorted(bad_versions)) or '?'} as a subnet router for a /16 with live traffic.",
                      "Sample runtime goroutines hourly (log line `runtime: goroutines=`).",
                      f"Expect growth of about x{rate} per hour until the kernel OOM-kills the process." if rate
                      else "Growth rate not measured.",
                      "Capture a goroutine profile near the end of the cycle."],
        "evidence": evidence,
        "version_matrix": list(versions.values()),
        "impact": {"affected": affected, "of": [n["name"] for n in case["nodes"] if n["role"] == "subnet-router"],
                   "basis": "same version and role as a node whose log shows the leak"},
        "ruled_out": [{"cause": r["cause"], "why": r["why"]} for r in diag["ruled_out"] if r["cause"] != "product_bug"],
        "pprof": {"node": pp["node"], "top_frame": top["frame"], "state": top["state"],
                  "share": round(top["count"] / pp["total"], 2)} if top and pp else None,
        "proposed_team": team,
        "workaround": f"pin affected nodes to {first_ok['version']}" if first_ok else None,
        "ask_customer": None if first_ok else
        f"Send logs for the same hours from one node still on {old_version}, "
        "so the regression boundary is shown, not assumed.",
    }


def validate_bundle(case: dict[str, Any], bundle: dict[str, Any], followup: bool) -> dict[str, Any]:
    raw = case_log(case, followup)
    ids = {n["id"] for n in case["nodes"]}
    ev = bundle["evidence"]
    verbatim = [e for e in ev if e["line"] in raw.splitlines() and e["node_id"] in ids and e["ts"]]
    statuses = {v["status"] for v in bundle["version_matrix"]}
    return _result([
        _chk("ticket link kept", str(bundle["ticket"]).startswith("https://"), str(bundle["ticket"])),
        _chk("evidence has timestamps and node IDs, every line verbatim in the logs",
             len(ev) >= 2 and len(verbatim) == len(ev), f"{len(verbatim)} of {len(ev)} evidence lines verified",
             [e["n"] for e in ev]),
        _chk("version matrix shows a bad version and a working baseline", {"bad", "ok"} <= statuses,
             "bad and ok versions both present" if {"bad", "ok"} <= statuses else
             "no log from a working version: the regression boundary is unproven"),
        _chk("impact scope counted from the fleet", bool(bundle["impact"]["affected"]),
             f"{len(bundle['impact']['affected'])} of {len(bundle['impact']['of'])} subnet routers"),
        _chk("customer-side causes ruled out with evidence", len(bundle["ruled_out"]) >= 3,
             f"{len(bundle['ruled_out'])} causes ruled out"),
        _chk("reproduction steps with a measured rate", "Growth rate not measured." not in bundle["reproduce"]
             and len(bundle["reproduce"]) >= 3, "growth rate from the logs"),
        _chk("owning team proposed from the profile", bool(bundle["proposed_team"]) and bool(bundle["pprof"])
             and bundle["pprof"]["share"] >= 0.5,
             f"{bundle['proposed_team'] or 'none'}; top frame holds {(bundle['pprof'] or {}).get('share', 0):.0%} of goroutines"),
    ])


def build(case: dict[str, Any], followup: bool = False) -> dict[str, Any]:
    diag = diagnose(case_log(case, followup), case.get("netchecks"))
    cause = diag["cause"]
    if cause == "relay_fallback":
        fix = build_relay_fix(case, diag)
        return {"diagnosis": diag, "kind": "firewall change", "draft": fix, "validation": validate_relay_fix(case, diag, fix)}
    if cause == "acl_deny" and case.get("acl"):
        fix = build_acl_fix(case)
        return {"diagnosis": diag, "kind": "access grant", "draft": fix, "validation": validate_grant(case, fix)}
    if cause == "product_bug":
        b = build_bundle(case, diag, followup)
        return {"diagnosis": diag, "kind": "engineering handoff", "draft": b, "validation": validate_bundle(case, b, followup)}
    return {"diagnosis": diag, "kind": None, "draft": None, "validation": None}
