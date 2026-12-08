"""Abuse policy framework: thresholds, response ladder, escalation, appeals. Pure data plus a rule-based builder."""
from __future__ import annotations

from collections import Counter
from typing import Any

from .detect import FLAG_AT, view

NEXT_HOP = "192.0.2.1"
BLACKHOLE = "65535:666"

POLICY: dict[str, Any] = {
    "flag_at": FLAG_AT,
    "classes": {
        "scan": {"title": "Outbound scanning", "auto_notify": True, "auto_limit_at": 0.8, "suspend_at": 0.9,
                 "escalation": "L1 abuse analyst; L2 Trust & Safety if the tenant repeats within 30 days"},
        "c2": {"title": "Botnet command and control", "auto_notify": True, "auto_block_requires": "threat-feed hit",
               "suspend_at": 0.9, "escalation": "L2 Trust & Safety same day; L3 network security if more than 3 tenants share a destination"},
        "spam": {"title": "Outbound spam", "auto_notify": True, "auto_port_block_at": 0.7, "suspend_at": 0.9,
                 "escalation": "L1 abuse analyst; delisting watch starts on any blocklist hit"},
        "proxy": {"title": "Proxy / relay farming", "auto_notify": True, "suspend_at": 0.9,
                  "escalation": "L2 Trust & Safety; Legal if the relay carries reported abuse"},
        "ddos": {"title": "Inbound DDoS against a tenant", "auto_notify": True, "escalation":
                 "L3 on-call network security; incident bridge above 5 Gbps"},
    },
    "appeals": {"window_hours": 72, "first_response_hours": 4,
                "rule": "A tenant is restored when registry facts (verified sender, registered VPN or scanner, no complaints) lower the score "
                "under the flag threshold; otherwise the reply lists what would change the decision."},
    "guards": ["null routing (RTBH) is refused for hosts that serve other tenants (shared infrastructure)",
               "suspension and RTBH always need a human approval; narrow, reversible host-scoped filters may be pre-approved"],
}


def _act(ip: str, key: str, title: str, config: str, effect: str, approval: str, reversible: bool = True,
         refused: str | None = None) -> dict[str, Any]:
    return {"id": f"{ip}:{key}", "key": key, "title": title, "config": config, "effect": effect, "approval": approval,
            "reversible": reversible, "mutating": True, "refused": refused}


def _where(ip: str, seed: int, n: int, ev: list[int], direction: str) -> list[str]:
    v = view(seed, n)
    fl = [v.fl(i) for i in (v.inn[ip] if direction == "in" else v.out[ip])]
    return [e for e, _ in Counter(f.egress for f in fl).most_common(6)]


def recommend(ip: str, det: dict, seed: int, n: int) -> dict[str, Any]:
    v = view(seed, n)
    prof = v.est["hosts"][ip]
    cls, score, f = det["cls"], det["score"], det["features"]
    pol = POLICY["classes"][cls]
    acts: list[dict[str, Any]] = [_act(ip, "notify", f"Notify tenant {prof['tenant']} with the evidence summary",
                                       f"abuse-notice tenant={prof['tenant']} host={ip} class={cls}",
                                       "Email and portal banner only; traffic unchanged.", "policy-auto")]
    edges = _where(ip, seed, n, det["evidence"], "in" if cls == "ddos" else "out")
    if cls == "scan":
        acts.append(_act(ip, "rate_limit", f"Rate-limit SYN probes from {ip}",
                         f"flow route {{ match {{ source {ip}/32; protocol tcp; tcp-flags syn; }} then {{ rate-limit 4400; }} }}",
                         "Caps the host at about 100 probes per second; established connections are untouched.",
                         "policy-auto" if score >= pol["auto_limit_at"] else "human"))
    elif cls == "c2":
        dst = f["destination"].split(":")[0]
        acts.append(_act(ip, "block_c2", f"Discard traffic from {ip} to {dst}",
                         f"flow route {{ match {{ source {ip}/32; destination {dst}/32; }} then {{ discard; }} }}",
                         "Cuts the bot from its controller; the tenant's other traffic is untouched.",
                         "policy-auto" if f["threat_feed_hit"] else "human"))
    elif cls == "spam":
        acts.append(_act(ip, "block_smtp", f"Block outbound TCP 25 from {ip}",
                         f"flow route {{ match {{ source {ip}/32; protocol tcp; destination-port =25; }} then {{ discard; }} }}",
                         "Stops direct-to-MX mail; the tenant can still relay through the provider's smarthost.",
                         "policy-auto" if score >= pol["auto_port_block_at"] else "human"))
    elif cls == "proxy":
        acts.append(_act(ip, "rate_limit", f"Rate-limit relay port {f['relay_port']} into {ip}",
                         f"flow route {{ match {{ destination {ip}/32; protocol tcp; destination-port ={f['relay_port']}; }} then {{ rate-limit 125000; }} }}",
                         "Throttles the relay to about 1 Mbps; other ports are untouched.", "human"))
    elif cls == "ddos":
        if f["subtype"] == "amplification":
            rule = (f"flow route {{ match {{ destination {ip}/32; protocol udp; source-port ={f['source_port']}; packet-length >=400; }} "
                    "then { discard; } }")
            acts.append(_act(ip, "flowspec", f"Flowspec: drop UDP source port {f['source_port']} replies to {ip} on {len(edges)} edges",
                             rule, "Surgical: drops only amplification replies; the victim's other traffic flows. Edges: " + ", ".join(edges),
                             "human"))
        else:
            acts.append(_act(ip, "flowspec", f"Flowspec: rate-limit SYN-only packets to {ip} on {len(edges)} edges",
                             f"flow route {{ match {{ destination {ip}/32; protocol tcp; tcp-flags syn; }} then {{ rate-limit 500000; }} }}",
                             "Keeps established sessions; limits new-connection floods. Edges: " + ", ".join(edges), "human"))
        acts.append(_act(ip, "divert", f"Divert {ip}/32 to scrubbing",
                         f"route {ip}/32 next-hop {NEXT_HOP} community [64512:100]",
                         "Traffic is cleaned in the scrubbing centre and returned; adds latency.", "human"))
        crit = prof["critical_shared"]
        acts.append(_act(ip, "rtbh", f"RTBH: null-route {ip}/32 (last resort)",
                         f"route {ip}/32 next-hop {NEXT_HOP} community [{BLACKHOLE}]",
                         "Finishes the attack by taking the victim offline.", "human", reversible=True,
                         refused="refused by guard: this host serves other tenants (shared DNS); null-routing it takes their service down. Use Flowspec or scrubbing."
                         if crit else None))
    if score >= pol.get("suspend_at", 2):
        acts.append(_act(ip, "suspend", f"Suspend tenant {prof['tenant']} (workload {ip})",
                         f"tenant suspend id={prof['tenant']} reason=abuse-{cls}",
                         "All of the tenant's workloads stop; the tenant can appeal within 72 hours.", "human", reversible=True))
    level = "L3 on-call network security" if cls == "ddos" else ("L2 Trust & Safety" if score >= 0.9 else "L1 abuse analyst")
    return {"actions": acts, "escalation": pol["escalation"], "route_to": level, "no_action": False}


def no_action(det: dict) -> dict[str, Any]:
    return {"actions": [], "escalation": "none", "route_to": "none", "no_action": True,
            "why": det.get("suppressed_by") or "score under the flag threshold"}
