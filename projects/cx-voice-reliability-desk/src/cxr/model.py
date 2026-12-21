"""Synthetic unified CX platform: three regions, each behind a different load balancer.

Voice quality uses the ITU-T G.107 E-model in its simplified form: R = 93.2 - delay impairment - loss impairment, MOS from R.
Load is split across the three usage-based product lines: voice minutes, messaging and AI agent sessions."""

from __future__ import annotations

import copy

VENDORS = {"us-east": "F5 BIG-IP", "us-west": "Citrix ADC", "eu-west": "Fortinet FortiGate"}
REGIONS = {
    "us-east": {"nodes": 4, "cap": 1200, "base": 640, "mix": {"voice": 0.55, "messaging": 0.20, "ai": 0.25}},
    "us-west": {"nodes": 4, "cap": 1200, "base": 520, "mix": {"voice": 0.62, "messaging": 0.21, "ai": 0.17}},
    "eu-west": {"nodes": 3, "cap": 900, "base": 470, "mix": {"voice": 0.58, "messaging": 0.18, "ai": 0.24}},
}
PREFIX = {"us-east": "e", "us-west": "s", "eu-west": "w"}
SLO = {
    "mos": 4.0,
    "sip_5xx_pct": 1.0,
    "ice_fail_pct": 3.0,
    "msg_fail_pct": 0.1,
    "ai_success_pct": 99.5,
    "ai_p95_ms": 2000,
    "budget_pct": 0.1,
    "util_pct": 85,
}

DEPENDENCIES = [
    {"id": "sip-core", "name": "SIP signaling core", "owner": "platform voice", "replicas": 3, "regions": ["us-east", "us-west", "eu-west"], "journeys": ["voice"]},
    {"id": "turn-relays", "name": "WebRTC TURN media relays", "owner": "platform voice", "replicas": 3, "regions": ["us-east", "us-west", "eu-west"], "journeys": ["voice"]},
    {"id": "ai-orchestrator", "name": "AI agent orchestrator", "owner": "platform AI", "replicas": 2, "regions": ["us-east", "us-west", "eu-west"], "journeys": ["ai_agent"]},
    {"id": "messaging-gateway", "name": "Messaging gateway", "owner": "platform messaging", "replicas": 2, "regions": ["us-east", "us-west", "eu-west"], "journeys": ["messaging"]},
    {"id": "session-store", "name": "Shared session database", "owner": "data platform", "replicas": 1, "regions": ["us-east", "us-west", "eu-west"], "journeys": ["voice", "messaging", "ai_agent"]},
    {"id": "dns-gslb", "name": "Global DNS and GSLB control plane", "owner": "network", "replicas": 1, "regions": ["us-east", "us-west", "eu-west"], "journeys": ["voice", "messaging", "ai_agent"]},
]

INCIDENTS = {
    "sbc-memory-leak": {
        "title": "Two US-East session border controllers leak memory and shed INVITEs during an agentic AI campaign",
        "region": "us-east", "bad_nodes": ["sbc-e2", "sbc-e3"], "loss_pct": 12.0, "delay_ms": 320, "sip_5xx_pct": 7.5, "ice_fail_pct": 8.0,
        "msg_fail_pct": 0.2, "ai_fail_pct": 1.6, "ai_latency_ms": 2600,
        "signal": "INVITE 503 rate on sbc-e2 and sbc-e3; RTP loss and one-way delay; WebRTC ICE failures; AI agent sessions and voice minutes above budget",
    },
    "turn-relay-saturation": {
        "title": "WebRTC TURN relays in EU-West saturate during an AI voice agent campaign",
        "region": "eu-west", "bad_nodes": ["sbc-w1"], "loss_pct": 12.0, "delay_ms": 520, "sip_5xx_pct": 6.0, "ice_fail_pct": 10.0,
        "msg_fail_pct": 0.05, "ai_fail_pct": 0.6, "ai_latency_ms": 1500,
        "signal": "ICE failures climbing; relay bandwidth 94%; agent sessions doubling usage-based minutes",
    },
    "lb-health-flap": {
        "title": "US-West load balancer health monitor flaps and drops SIP persistence",
        "region": "us-west", "bad_nodes": ["sbc-s1", "sbc-s2"], "loss_pct": 0.4, "delay_ms": 95, "sip_5xx_pct": 0.3, "ice_fail_pct": 0.4,
        "msg_fail_pct": 0.02, "ai_fail_pct": 0.1, "ai_latency_ms": 1000,
        "signal": "monitor state changes 38 in 10 minutes; SIP dialogs re-routed mid-call; journeys inside their targets",
    },
}


def r_factor(delay_ms: float, loss_pct: float) -> float:
    delay = 0.024 * delay_ms + (0.11 * (delay_ms - 177.3) if delay_ms > 177.3 else 0.0)
    loss = 30 * (loss_pct / (loss_pct + 10))
    return 93.2 - delay - loss


def mos(delay_ms: float, loss_pct: float) -> float:
    r = max(0.0, min(100.0, r_factor(delay_ms, loss_pct)))
    return round(1 + 0.035 * r + 7e-6 * r * (r - 60) * (100 - r), 2)


def node_ids(region: str) -> list[str]:
    return [f"sbc-{PREFIX[region]}{i}" for i in range(1, REGIONS[region]["nodes"] + 1)]


def fleet() -> dict:
    return {r: {"vendor": VENDORS[r], "nodes": {n: {"up": True, "draining": False, "weight": 100} for n in node_ids(r)}, "cap": v["cap"], "load": v["base"], "mix": dict(v["mix"])}
            for r, v in REGIONS.items()}


def _usage(load: int, mix: dict) -> dict:
    voice = round(load * mix["voice"])
    messaging = round(load * mix["messaging"])
    return {"voice": voice, "messaging": messaging, "ai": load - voice - messaging}


def observe(state: dict, incident: str) -> dict:
    inc = INCIDENTS[incident]
    out = {}
    for region, d in state.items():
        live = [n for n, s in d["nodes"].items() if s["up"] and not s["draining"]]
        bad = [n for n in live if region == inc["region"] and n in inc["bad_nodes"]]
        share = len(bad) / len(live) if live else 1.0
        loss = round(inc["loss_pct"] * share, 2)
        delay = round(40 + (inc["delay_ms"] - 40) * share)
        sip = round(inc["sip_5xx_pct"] * share, 2)
        ice = round(inc["ice_fail_pct"] * share, 2)
        msg = round(0.02 + inc["msg_fail_pct"] * share, 3)
        ai_ok = round(100 - inc["ai_fail_pct"] * share, 2)
        ai_p95 = round(900 + (inc["ai_latency_ms"] - 900) * share)
        cap = d["cap"] * len(live) / len(d["nodes"])
        util = round(100 * d["load"] / cap, 1) if cap else (100.0 if d["load"] else 0.0)
        sat = max(0.0, (util - SLO["util_pct"]) / 15)
        loss = round(loss + 6 * sat, 2)
        delay = round(delay + 150 * sat)
        ice = round(ice + 2 * sat, 2)
        msg = round(msg + 0.8 * sat, 3)
        ai_ok = round(max(0.0, ai_ok - 4 * sat), 2)
        ai_p95 = round(ai_p95 + 800 * sat)
        out[region] = {
            "vendor": d["vendor"], "live": len(live), "bad": bad, "load": d["load"], "capacity": round(cap), "util_pct": util,
            "usage": _usage(d["load"], d["mix"]),
            "voice": {"mos": mos(delay, loss), "loss_pct": loss, "delay_ms": delay, "sip_5xx_pct": sip, "ice_fail_pct": ice},
            "messaging": {"fail_pct": msg},
            "ai_agent": {"success_pct": ai_ok, "p95_ms": ai_p95},
        }
    return out


def burn_rate(obs: dict) -> float:
    worst = max(o["voice"]["sip_5xx_pct"] for o in obs.values())
    return round(worst / SLO["budget_pct"], 1)


def breaches(obs: dict) -> list[str]:
    out = []
    for r, o in obs.items():
        v, m, a = o["voice"], o["messaging"], o["ai_agent"]
        parts = []
        if v["mos"] < SLO["mos"]:
            parts.append(f"voice MOS {v['mos']}")
        if v["sip_5xx_pct"] > SLO["sip_5xx_pct"]:
            parts.append(f"SIP 5xx {v['sip_5xx_pct']}%")
        if v["ice_fail_pct"] > SLO["ice_fail_pct"]:
            parts.append(f"WebRTC ICE failures {v['ice_fail_pct']}%")
        if m["fail_pct"] > SLO["msg_fail_pct"]:
            parts.append(f"messaging failures {m['fail_pct']}%")
        if a["success_pct"] < SLO["ai_success_pct"]:
            parts.append(f"AI agent success {a['success_pct']}%")
        if a["p95_ms"] > SLO["ai_p95_ms"]:
            parts.append(f"AI agent p95 {a['p95_ms']} ms")
        if parts:
            out.append(f"{r}: " + ", ".join(parts))
    return out


def usage(obs: dict) -> dict:
    sessions = {"voice": sum(o["usage"]["voice"] for o in obs.values()), "messaging": sum(o["usage"]["messaging"] for o in obs.values()), "ai": sum(o["usage"]["ai"] for o in obs.values())}
    total = sum(sessions.values())
    return {"sessions": sessions, "total": total, "share_pct": {k: round(100 * v / total, 1) if total else 0.0 for k, v in sessions.items()}}


def dependencies() -> dict:
    rows = [{**d, "single_point_of_failure": d["replicas"] < 2} for d in DEPENDENCIES]
    return {"dependencies": rows, "spofs": [d["id"] for d in rows if d["single_point_of_failure"]]}


def drill(dependency: str) -> dict | None:
    dep = next((d for d in DEPENDENCIES if d["id"] == dependency), None)
    if dep is None:
        return None
    if dep["replicas"] >= 2:
        return {"dependency": dep["id"], "name": dep["name"], "status": "holds", "replicas": dep["replicas"],
                "blast_radius": {"regions": [], "journeys": []},
                "summary": f"Failover holds: one of {dep['replicas']} replicas lost; {dep['replicas'] - 1} remaining carry the {', '.join(dep['journeys'])} traffic with no expected SLO breach."}
    return {"dependency": dep["id"], "name": dep["name"], "status": "fails", "replicas": dep["replicas"],
            "blast_radius": {"regions": dep["regions"], "journeys": dep["journeys"]},
            "summary": f"Single point of failure: all {len(dep['regions'])} regions and the {', '.join(dep['journeys'])} journeys are affected; add a second replica and a health-checked failover path, then run this game day again."}


def clone(state: dict) -> dict:
    return copy.deepcopy(state)
