"""A small model of one managed site, and the checks run against it. Symptoms, evidence and fix
tests are all computed from this one state, so they cannot disagree."""

from __future__ import annotations

from typing import Any

State = dict[str, Any]


def meets_sla(link: State, sla: State) -> bool:
    return (
        link["up"]
        and link["loss"] <= sla["loss"]
        and link["jitter"] <= sla["jitter"]
        and link["latency"] <= sla["latency"]
    )


def voice_path(s: State) -> str | None:
    """First preferred link that meets the voice SLA, else the first one that is up."""
    order = s["voice_rule"]["order"]
    for name in order:
        if meets_sla(s["wan"][name], s["voice_rule"]["sla"]):
            return name
    return next((n for n in order if s["wan"][n]["up"]), None)


def mos(link: State, priority_queue: bool) -> float:
    """Simplified ITU-T G.107 E-model estimate of call quality, 1.0 (bad) to about 4.4."""
    delay = link["latency"] / 2 + link["jitter"] * 2 + 10
    r = 93.2 - (delay / 40 if delay < 160 else (delay - 120) / 10)
    r -= 2.5 * link["loss"]
    if not priority_queue:
        r -= 12
    r = max(0.0, min(100.0, r))
    return round(1 + 0.035 * r + 7e-6 * r * (r - 60) * (100 - r), 2)


def calls_ok(s: State) -> tuple[bool, str]:
    path = voice_path(s)
    if path is None:
        return False, "no circuit is up for voice"
    score = mos(s["wan"][path], s["qos"]["voice_priority"])
    return score >= 3.8, f"voice goes out {path}, estimated MOS {score}"


def survives_loss(s: State) -> tuple[bool, str]:
    for gone in s["wan"]:
        other = {**s, "wan": {**s["wan"], gone: {**s["wan"][gone], "up": False}}}
        left = voice_path(other)
        if left is None or left == gone:
            return False, f"if {gone} fails, voice has no path"
    return True, "voice still has a path when either circuit fails"


def bgp_up(s: State) -> tuple[bool, str]:
    b = s["bgp"]
    if b["remote_as"] != b["peer_as"]:
        return False, f"neighbor {b['neighbor']} stays in Active: configured AS {b['remote_as']}"
    return True, f"neighbor {b['neighbor']} Established with AS {b['remote_as']}"


def vlan_internet(s: State, vlan: str) -> tuple[bool, str]:
    pol = next(
        (p for p in s["policies"] if p["src"] == vlan and p["dst"] == "wan" and p["accept"]), None
    )
    if pol is None:
        return False, f"no firewall policy lets {vlan} out"
    if not pol["nat"]:
        return False, f"policy {pol['id']} lets {vlan} out without NAT, so replies never return"
    return True, f"{vlan} leaves through policy {pol['id']} with NAT"


def guest_isolated(s: State) -> tuple[bool, str]:
    bad = [p for p in s["policies"] if p["src"] == "guest" and p["dst"] != "wan" and p["accept"]]
    bad += [p for p in s["policies"] if p["src"] == "any" and p["accept"]]
    if bad:
        return False, f"policy {bad[0]['id']} lets guest Wi-Fi reach internal networks"
    return True, "guest Wi-Fi reaches the internet only"


def phones_audio(s: State) -> tuple[bool, str]:
    if s["sip_alg"]:
        return False, "the SIP ALG rewrites call setup, so audio goes one way and phones drop"
    return True, "call setup passes through unchanged"


def gateway_ok(s: State) -> tuple[bool, str]:
    v = s["vrrp"]
    master = "FGT-A"
    if v["track_ip"] and v["uplink_a_down"]:
        master = "FGT-B"
    if v["backup_priority"] > v["primary_priority"]:
        master = "FGT-B"
    if master == "FGT-A" and v["uplink_a_down"]:
        return False, "FGT-A stays VRRP master although its uplink is dead"
    return True, f"{master} holds the gateway address and has a live uplink"


def planned_failback(s: State) -> tuple[bool, str]:
    v = s["vrrp"]
    if v["backup_priority"] > v["primary_priority"]:
        return False, "FGT-B would stay master after FGT-A's uplink returns"
    return True, "FGT-A takes the gateway back once its uplink returns"


CHECKS = {
    "calls": ("Call quality is good (MOS 3.8 or better)", calls_ok),
    "survive": ("Voice survives the loss of either circuit", survives_loss),
    "bgp": ("BGP session to the carrier is up", bgp_up),
    "vlan": ("New warehouse VLAN reaches the internet", lambda s: vlan_internet(s, "warehouse")),
    "guest": ("Guest Wi-Fi cannot reach the office network", guest_isolated),
    "audio": ("Phones stay registered with two-way audio", phones_audio),
    "gateway": ("Users have a working default gateway", gateway_ok),
    "failback": ("The preferred router takes over again after repair", planned_failback),
}


def run_checks(s: State, ids: list[str]) -> list[dict[str, Any]]:
    out = []
    for cid in ids:
        label, fn = CHECKS[cid]
        ok, why = fn(s)
        out.append({"id": cid, "label": label, "ok": ok, "why": why})
    return out
