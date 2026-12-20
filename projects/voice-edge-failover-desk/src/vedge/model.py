"""Synthetic voice edge: three regions, each a pool of session border controllers behind a load balancer.

Quality uses the ITU-T G.107 E-model in its simplified form: R = 93.2 - delay impairment - loss impairment, MOS from R."""

from __future__ import annotations

import copy

VENDORS = {"us-east": "F5 BIG-IP", "us-west": "Citrix ADC", "eu-west": "Fortinet FortiGate"}
REGIONS = {
    "us-east": {"nodes": 4, "cap": 1200, "base": 640},
    "us-west": {"nodes": 4, "cap": 1200, "base": 520},
    "eu-west": {"nodes": 3, "cap": 900, "base": 470},
}
PREFIX = {"us-east": "e", "us-west": "s", "eu-west": "w"}
SLO = {"mos": 4.0, "sip_5xx_pct": 1.0, "budget_pct": 0.1}

INCIDENTS = {
    "sbc-memory-leak": {
        "title": "Two US-East session border controllers leak memory and shed INVITEs",
        "region": "us-east", "bad_nodes": ["sbc-e2", "sbc-e3"], "loss_pct": 12.0, "delay_ms": 320, "sip_5xx_pct": 7.5,
        "signal": "INVITE 503 rate 7.5% on sbc-e2 and sbc-e3; RTP loss 12%; one-way delay 320 ms",
    },
    "turn-relay-saturation": {
        "title": "WebRTC TURN relays in EU-West saturate during an AI voice agent campaign",
        "region": "eu-west", "bad_nodes": ["sbc-w1"], "loss_pct": 12.0, "delay_ms": 520, "sip_5xx_pct": 6.0,
        "signal": "ICE failures 12%; relay bandwidth 94%; agent sessions double usage-based minutes",
    },
    "lb-health-flap": {
        "title": "US-West load balancer health monitor flaps and drops persistence",
        "region": "us-west", "bad_nodes": ["sbc-s1", "sbc-s2", "sbc-s3", "sbc-s4"], "loss_pct": 0.4, "delay_ms": 95, "sip_5xx_pct": 0.3,
        "signal": "monitor state changes 38 in 10 minutes; SIP dialogs re-routed mid-call; media quality inside the target",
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
    return {r: {"vendor": VENDORS[r], "nodes": {n: {"up": True, "draining": False, "weight": 100} for n in node_ids(r)}, "cap": v["cap"], "load": v["base"]}
            for r, v in REGIONS.items()}


def observe(state: dict, incident: str) -> dict:
    inc = INCIDENTS[incident]
    out = {}
    for region, d in state.items():
        live = [n for n, s in d["nodes"].items() if s["up"] and not s["draining"]]
        bad = [n for n in live if region == inc["region"] and n in inc["bad_nodes"]]
        share = len(bad) / len(live) if live else 1.0
        loss = round(inc["loss_pct"] * share, 2)
        delay = round(40 + (inc["delay_ms"] - 40) * share)
        e5 = round(inc["sip_5xx_pct"] * share, 2)
        cap = d["cap"] * len(live) / len(d["nodes"])
        util = round(100 * d["load"] / cap, 1) if cap else 999.0
        sat = max(0.0, (util - 85) / 15)
        loss = round(loss + 6 * sat, 2)
        delay = round(delay + 150 * sat)
        out[region] = {"vendor": d["vendor"], "live": len(live), "bad": bad, "load": d["load"], "capacity": round(cap), "util_pct": util,
                       "loss_pct": loss, "delay_ms": delay, "sip_5xx_pct": e5, "mos": mos(delay, loss)}
    return out


def burn_rate(sip_5xx_pct: float) -> float:
    return round(sip_5xx_pct / SLO["budget_pct"], 1)


def breaches(obs: dict) -> list[str]:
    return [f"{r}: " + ", ".join(x for x in (f"MOS {o['mos']}" if o["mos"] < SLO["mos"] else "", f"SIP 5xx {o['sip_5xx_pct']}%" if o["sip_5xx_pct"] > SLO["sip_5xx_pct"] else "") if x)
            for r, o in obs.items() if o["mos"] < SLO["mos"] or o["sip_5xx_pct"] > SLO["sip_5xx_pct"]]


def clone(state: dict) -> dict:
    return copy.deepcopy(state)
