"""Failover options tested on a copy of the fleet, a gate, and vendor configuration for the chosen option."""

from __future__ import annotations

from . import model

ACTIVE_CALLS_PER_NODE = 90


def options(incident: str) -> list[dict]:
    inc = model.INCIDENTS[incident]
    r = inc["region"]
    others = [x for x in model.REGIONS if x != r]
    opts = [
        {"id": "drain-bad-nodes", "title": f"Drain {', '.join(inc['bad_nodes'])} (stop new sessions, keep live calls)", "kind": "drain", "region": r, "nodes": inc["bad_nodes"]},
        {"id": "drain-and-shift", "title": f"Drain {', '.join(inc['bad_nodes'])} and move 25% of {r} traffic to {others[0]} and {others[1]}", "kind": "drain-shift", "region": r, "nodes": inc["bad_nodes"], "pct": 25, "to": others},
        {"id": "shift-region", "title": f"Move 40% of {r} traffic to {others[0]} and {others[1]}", "kind": "shift", "region": r, "pct": 40, "to": others},
        {"id": "kill-region", "title": f"Take the whole {r} pool out of rotation", "kind": "kill", "region": r},
        {"id": "restart-nodes", "title": f"Hard restart {', '.join(inc['bad_nodes'])} now", "kind": "restart", "region": r, "nodes": inc["bad_nodes"]},
    ]
    return opts


def apply(state: dict, opt: dict) -> tuple[dict, int]:
    s = model.clone(state)
    r = opt["region"]
    dropped = 0
    if opt["kind"] == "drain":
        for n in opt["nodes"]:
            s[r]["nodes"][n]["draining"] = True
    elif opt["kind"] in ("shift", "drain-shift"):
        for n in opt.get("nodes", []):
            s[r]["nodes"][n]["draining"] = True
        moved = round(s[r]["load"] * opt["pct"] / 100)
        s[r]["load"] -= moved
        for o in opt["to"]:
            s[o]["load"] += moved // len(opt["to"])
    elif opt["kind"] == "kill":
        moved = s[r]["load"]
        s[r]["load"] = 0
        for n in s[r]["nodes"].values():
            n["up"] = False
        for o in (x for x in s if x != r):
            s[o]["load"] += moved // 2
        dropped = len(s[r]["nodes"]) * ACTIVE_CALLS_PER_NODE
    elif opt["kind"] == "restart":
        for n in opt["nodes"]:
            s[r]["nodes"][n]["up"] = False
        dropped = len(opt["nodes"]) * ACTIVE_CALLS_PER_NODE
    return s, dropped


def evaluate(state: dict, incident: str) -> list[dict]:
    res = []
    for opt in options(incident):
        after_state, dropped = apply(state, opt)
        after = model.observe(after_state, incident)
        left = model.breaches(after)
        worst = max(after.values(), key=lambda o: o["util_pct"])
        reasons = []
        if dropped:
            reasons.append(f"drops about {dropped} live calls")
        if worst["util_pct"] > model.SLO["util_pct"]:
            reasons.append(f"a region would run at {worst['util_pct']}% of capacity (limit {model.SLO['util_pct']}%)")
        res.append({**opt, "dropped_calls": dropped, "breaches_after": left, "cleared": not left, "peak_util_pct": worst["util_pct"],
                    "after": after, "usage_after": model.usage(after), "gate": {"allowed": not reasons, "reasons": reasons}})
    return res


def recommend(res: list[dict], before: dict) -> str | None:
    if not model.breaches(before):
        return "hold"
    ok = [o for o in res if o["gate"]["allowed"] and o["cleared"]]
    return min(ok, key=lambda o: (o["dropped_calls"], len(o.get("to", [])), o["peak_util_pct"]))["id"] if ok else None


def vendor_config(region: str, opt: dict) -> dict:
    nodes, v, kind = opt.get("nodes", []), model.VENDORS[region], opt["kind"]
    if kind in ("kill", "restart"):
        return {"vendor": v, "commands": ["# not generated: the gate blocks this option"], "reversible": False}
    cmd: list[str] = []
    if kind in ("drain", "drain-shift"):
        cmd += {"F5 BIG-IP": [f"tmsh modify ltm pool pool_sip_{region} members modify {{ {n}:5060 {{ session user-disabled }} }}" for n in nodes],
                "Citrix ADC": [f"disable serviceGroup sg_sip_{region} {n} 5060 -graceFul YES -delay 600" for n in nodes],
                "Fortinet FortiGate": [f"config firewall vip\n  edit vip_sip_{region}\n    config realservers\n      edit {n}\n        set status standby\n      next\n    end\n  next\nend" for n in nodes]}[v]
    if kind in ("shift", "drain-shift"):
        w = 100 - opt["pct"]
        cmd += {"F5 BIG-IP": [f"tmsh modify gtm wideip a sip.{region}.example pools modify {{ pool_{region} {{ ratio {w} }} }}"],
                "Citrix ADC": [f"set gslb vserver gv_sip_{region} -weight {w}"],
                "Fortinet FortiGate": [f"config load-balance virtual-server\n  edit vs_{region}\n    set weight {w}\n  next\nend"]}[v]
    return {"vendor": v, "commands": cmd, "reversible": True}


def facts(incident: str, res: list[dict], rec: str | None) -> tuple[str, str]:
    inc = model.INCIDENTS[incident]
    pick = next((o for o in res if o["id"] == rec), None)
    if rec == "hold":
        t = f"{inc['title']}. No journey target is breached (voice, WebRTC, messaging and AI agent SLOs are inside their service levels), so hold and fix the load balancer monitor timers before the next peak."
    elif pick:
        t = (f"{inc['title']}. Recommended: {pick['title']}. It drops {pick['dropped_calls']} live calls and peak utilisation is {pick['peak_util_pct']} percent. "
             f"Blocked options: {sum(1 for o in res if not o['gate']['allowed'])}.")
    else:
        t = f"{inc['title']}. No option clears the breach inside the gate; page the on-call lead."
    return t, t
