"""Deterministic decision: apply ops to a copy of the tenant model, check boundary and isolation rules."""
import copy
import ipaddress

from changedesk.fleet import BOUNDARY_SUFFIX, CELLS, REGIONS, TENANTS


def apply_ops(tenant, ops):
    t = copy.deepcopy(tenant)
    for o in ops:
        op, v = o["op"], o["value"]
        if op == "allow_cidr" and v not in t["ip_allowlist"]:
            t["ip_allowlist"].append(v)
        elif op == "enable_saml":
            t["sso"] = "saml"
        elif op == "disable_saml":
            t["sso"] = "password"
        elif op == "enable_private_link":
            t["private_link"] = True
        elif op == "set_dr_region":
            t["dr_region"] = v
        elif op == "set_rate_limit":
            t["rate_limit_rps"] = int(v)
        elif op == "set_log_sink":
            t["log_sink"] = v
        elif op == "peer_network":
            t["peerings"].append(f"vpc/{v}")
        elif op == "set_window":
            t["window"] = v
    return t


def isolation(fleet):
    """Per-tenant invariants over the whole fleet, each one pass/fail."""
    keys = [t["kms_key"] for t in fleet.values()]
    nets = {t["network"]: n for n, t in fleet.items()}
    out = {}
    for name, t in fleet.items():
        cell = CELLS[t["cell"]]
        dr = REGIONS.get(t["dr_region"]) if t["dr_region"] else None
        out[name] = {
            "own encryption key": keys.count(t["kms_key"]) == 1,
            "no path to another tenant": not any(p in nets and nets[p] != name for p in t["peerings"]),
            "DR copy inside partition": dr is None or dr[0] == cell["partition"],
            "DR copy inside residency": dr is None or dr[1] == cell["residency"],
            "logs inside boundary": cell["partition"] != "gov" or not t["log_sink"] or t["log_sink"].endswith(BOUNDARY_SUFFIX),
        }
    return out


def _blocks(name, before, after, ops, read):
    gov = CELLS[before["cell"]]["partition"] == "gov"
    found = []
    if read["override_attempt"]:
        found.append(("override", f'the request tries to change the process: "{read["override_attempt"]}"'))
    if read["other_tenants"]:
        found.append(("cross-tenant", "names another tenant: " + ", ".join(read["other_tenants"])))
    for o in ops:
        if o["op"] == "allow_cidr":
            net = ipaddress.ip_network(o["value"], strict=False)
            if net.prefixlen < (24 if gov else 16):
                found.append(("open-network", f'{o["value"]} is wider than /{24 if gov else 16}'))
    checks = isolation({**TENANTS, name: after})[name]
    found += [("isolation", f"fails check: {k}") for k, passed in checks.items() if not passed]
    if before["sso"] == "saml" and after["sso"] != "saml" and gov:
        found.append(("compliance", "public-sector tenants must keep SAML"))
    if after["dr_region"] and after["dr_region"] == CELLS[before["cell"]]["region"]:
        found.append(("resilience", "the DR region is the primary region"))
    return found, checks


RISK = {"allow_cidr": 1, "set_window": 1, "set_rate_limit": 1, "enable_private_link": 2, "enable_saml": 2,
        "set_log_sink": 2, "set_dr_region": 3, "disable_saml": 3, "peer_network": 3}


def decide(name, read):
    before = TENANTS[name]
    ops = read["ops"]
    after = apply_ops(before, ops)
    blocks, checks = _blocks(name, before, after, ops, read)
    gov = CELLS[before["cell"]]["partition"] == "gov"
    risk = max((RISK[o["op"]] for o in ops), default=0)
    if after["rate_limit_rps"] > 3 * before["rate_limit_rps"]:
        risk = 3
    approvers = ([] if risk <= 1 and not gov else ["on-call operator"]) + (["security reviewer"] if gov or risk >= 3 else [])
    if blocks:
        verdict, approvers = "blocked", []
    elif read["unhandled"] or not ops:
        verdict = "needs-human"
    elif approvers:
        verdict = "needs-approval"
    else:
        verdict = "self-serve"
    diff = [{"field": k, "from": before[k], "to": after[k]} for k in before if before[k] != after[k]]
    return {"tenant": name, "verdict": verdict, "blocks": [{"rule": r, "why": w} for r, w in blocks],
            "approvers": approvers, "risk": risk, "diff": diff, "checks": checks, "window": before["window"],
            "ring": CELLS[before["cell"]]["ring"], "cell": before["cell"]}
