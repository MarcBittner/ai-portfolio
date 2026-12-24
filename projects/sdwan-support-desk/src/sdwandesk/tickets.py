"""Five sample tickets. All customers, carriers, circuit IDs and addresses are invented."""

from __future__ import annotations

import copy
from typing import Any

from .network import State, mos, voice_path


def _link(carrier: str, cid: str, latency: int, jitter: int, loss: float, up: bool = True) -> State:
    return {"carrier": carrier, "circuit": cid, "latency": latency, "jitter": jitter,
            "loss": loss, "up": up}  # fmt: skip


def base_state() -> State:
    return {
        "wan": {
            "wan1": _link("Northline Fiber", "NLF-OH-204471", 14, 2, 0.0),
            "wan2": _link("Tri-County Cable", "TCC-8830-117", 31, 8, 0.2),
        },
        "voice_rule": {
            "order": ["wan1", "wan2"],
            "sla": {"loss": 1.0, "jitter": 30, "latency": 150},
        },
        "qos": {"voice_priority": True},
        "bgp": {"neighbor": "203.0.113.1", "local_as": 65021, "remote_as": 64500, "peer_as": 64500},
        "policies": [
            {"id": 1, "src": "office", "dst": "wan", "nat": True, "accept": True},
            {"id": 2, "src": "voice", "dst": "wan", "nat": True, "accept": True},
            {"id": 3, "src": "guest", "dst": "wan", "nat": True, "accept": True},
        ],
        "sip_alg": False,
        "vrrp": {
            "primary_priority": 200,
            "backup_priority": 100,
            "track_ip": None,
            "uplink_a_down": False,
        },  # fmt: skip
    }


def _choppy() -> State:
    s = base_state()
    s["wan"]["wan1"] = _link("Northline Fiber", "NLF-OH-204471", 90, 60, 8.0)
    s["voice_rule"]["sla"] = {"loss": 10.0, "jitter": 100, "latency": 400}
    return s


def _bgp() -> State:
    s = base_state()
    s["bgp"]["remote_as"] = 64550
    return s


def _vlan() -> State:
    s = base_state()
    s["policies"].append({"id": 4, "src": "warehouse", "dst": "wan", "nat": False, "accept": True})
    return s


def _sip() -> State:
    s = base_state()
    s["sip_alg"] = True
    return s


def _vrrp() -> State:
    s = base_state()
    s["vrrp"]["uplink_a_down"] = True
    s["wan"]["wan1"]["up"] = False
    return s


def _set(path: tuple, value: Any):
    def apply(s: State) -> None:
        target = s
        for key in path[:-1]:
            target = target[key]
        target[path[-1]] = value

    return apply


def _policy_nat(s: State) -> None:
    next(p for p in s["policies"] if p["id"] == 4)["nat"] = True


def _allow_any(s: State) -> None:
    s["policies"].append({"id": 5, "src": "any", "dst": "any", "nat": True, "accept": True})


def _pin_wan2(s: State) -> None:
    s["voice_rule"]["order"] = ["wan2"]


def fix(fid: str, label: str, config: str, apply) -> dict[str, Any]:
    return {"id": fid, "label": label, "config": config, "apply": apply}


TICKETS: list[dict[str, Any]] = [
    {
        "id": "T-1041", "priority": "P2", "customer": "Maple Street Dental", "site": "Dayton office",
        "title": "Calls are choppy since this morning", "state": _choppy,
        "said": "Patients keep saying we cut out. Internet seems fine otherwise.",
        "checks": ["calls", "survive", "guest"], "carrier": "wan1",
        "cause": "The fiber circuit is losing packets, and the voice SLA is so loose that SD-WAN never moves calls off it.",
        "fixes": [
            fix("sla", "Tighten the voice SLA so calls move to the healthy circuit",
                "# SD-WAN performance SLA for voice\nconfig system sdwan\n  config health-check\n    edit \"voice\"\n      config sla\n        edit 1\n          set latency-threshold 150\n          set jitter-threshold 30\n          set packetloss-threshold 1\n        next\n      end\n    next\n  end\nend",
                _set(("voice_rule", "sla"), {"loss": 1.0, "jitter": 30, "latency": 150})),
            fix("pin", "Pin voice to the cable circuit only",
                "# SD-WAN rule: voice\nset priority-members 2", _pin_wan2),
            fix("qos", "Raise the voice queue priority again", "set priority high",
                _set(("qos", "voice_priority"), True)),
        ],
    },
    {
        "id": "T-1042", "priority": "P1", "customer": "Harbor Freight Forwarding", "site": "Toledo depot",
        "title": "No route to the carrier after last night's change", "state": _bgp,
        "said": "Our fiber link is lit but nothing goes over it.",
        "checks": ["bgp", "guest", "gateway"], "carrier": "wan1",
        "cause": "The neighbor was typed with the wrong remote AS. The carrier's AS on the order is 64500.",
        "fixes": [
            fix("asn", "Set the neighbor's remote AS to the carrier's",
                "config router bgp\n  config neighbor\n    edit \"203.0.113.1\"\n      set remote-as 64500\n    next\n  end\nend",
                _set(("bgp", "remote_as"), 64500)),
            fix("local", "Change our own AS to match the neighbor statement",
                "config router bgp\n  set as 64550\nend", _set(("bgp", "local_as"), 64550)),
            fix("clear", "Clear the BGP session and wait", "execute router clear bgp all",
                lambda s: None),
        ],
    },
    {
        "id": "T-1043", "priority": "P2", "customer": "Ridgeview Supply", "site": "Columbus warehouse",
        "title": "New warehouse scanners have no internet", "state": _vlan,
        "said": "We added the scanner network yesterday. They get an address but load nothing.",
        "checks": ["vlan", "guest", "calls"], "carrier": None,
        "cause": "The new VLAN's firewall policy was built without NAT.",
        "fixes": [
            fix("nat", "Turn on NAT in the warehouse policy",
                "config firewall policy\n  edit 4\n    set nat enable\n  next\nend", _policy_nat),
            fix("anyany", "Add an allow-all policy to get them working",
                "config firewall policy\n  edit 5\n    set srcintf \"any\"\n    set dstintf \"any\"\n    set srcaddr \"all\"\n    set dstaddr \"all\"\n    set service \"ALL\"\n    set action accept\n    set nat enable\n  next\nend",
                _allow_any),
            fix("sip", "Disable the SIP helper", "config system settings\n  set default-voip-alg-mode kernel-helper-based\nend",
                _set(("sip_alg",), False)),
        ],
    },
    {
        "id": "T-1044", "priority": "P2", "customer": "Lakeside Family Law", "site": "Cleveland suite",
        "title": "One-way audio on the new hosted phones", "state": _sip,
        "said": "We can hear callers, they can't hear us, and phones drop off every few minutes.",
        "checks": ["audio", "calls", "guest"], "carrier": None,
        "cause": "The firewall's SIP application layer gateway is rewriting the phones' call setup.",
        "fixes": [
            fix("alg", "Turn off the SIP ALG and helper",
                "config system settings\n  set sip-expectation disable\n  set sip-nat-trace disable\n  set default-voip-alg-mode kernel-helper-based\nend\nconfig system session-helper\n  delete <id of the \"sip\" entry>\nend\n# then reboot or clear SIP sessions",
                _set(("sip_alg",), False)),
            fix("qos", "Give voice a higher queue priority", "set priority high",
                _set(("qos", "voice_priority"), True)),
            fix("anyany", "Open all ports to the phone provider and everything else",
                "config firewall policy\n  edit 5\n    set srcintf \"any\"\n    set dstintf \"any\"\n    set action accept\n  next\nend",
                _allow_any),
        ],
    },
    {
        "id": "T-1045", "priority": "P1", "customer": "Cedar Point Credit Union", "site": "Sandusky branch",
        "title": "Branch offline although there is a second firewall", "state": _vrrp,
        "said": "The whole branch is down. We paid for a backup box so this would not happen.",
        "checks": ["gateway", "failback", "guest"], "carrier": "wan1",
        "cause": "The fiber is down, but VRRP does not watch the uplink, so the first firewall keeps the gateway address.",
        "fixes": [
            fix("track", "Make VRRP watch the uplink (vrdst)",
                "config system interface\n  edit \"lan\"\n    config vrrp\n      edit 10\n        set priority 200\n        set vrdst 203.0.113.1\n        set vrdst-priority 50\n      next\n    end\n  next\nend",
                _set(("vrrp", "track_ip"), "203.0.113.1")),
            fix("swap", "Give the backup firewall the higher priority",
                "# on FGT-B\nset priority 250", _set(("vrrp", "backup_priority"), 250)),
            fix("ping", "Reboot FGT-A", "execute reboot", lambda s: None),
        ],
    },
]  # fmt: skip

BY_ID = {t["id"]: t for t in TICKETS}


def evidence(tid: str, s: State) -> list[dict[str, str]]:
    """Readings shown to the engineer, written from the state being tested."""
    w1, w2 = s["wan"]["wan1"], s["wan"]["wan2"]
    links = "\n".join(
        f"{n}  {x['carrier']:<17} {x['circuit']:<14} {'up  ' if x['up'] else 'DOWN'} "
        f"latency {x['latency']:>3} ms  jitter {x['jitter']:>2} ms  loss {x['loss']}%"
        for n, x in (("wan1", w1), ("wan2", w2))
    )
    out = [{"title": "SD-WAN path readings", "text": links}]
    if tid == "T-1041":
        sla = s["voice_rule"]["sla"]
        path = voice_path(s)
        out.append({"title": "Voice steering rule", "text":
            f"members: {', '.join(s['voice_rule']['order'])}\nSLA: latency <= {sla['latency']} ms, jitter <= {sla['jitter']} ms, loss <= {sla['loss']}%\n"
            f"active member: {path}  (MOS {mos(s['wan'][path], s['qos']['voice_priority'])})"})  # fmt: skip
    if tid == "T-1042":
        b = s["bgp"]
        out.append({"title": "get router info bgp summary", "text":
            f"local AS {b['local_as']}\nNeighbor     AS     State\n{b['neighbor']}  {b['remote_as']}  Active"})  # fmt: skip
        out.append(
            {
                "title": "Carrier order form",
                "text": f"Peer {b['neighbor']}, carrier AS {b['peer_as']}",
            }
        )
    if tid in ("T-1043", "T-1044"):
        rows = "\n".join(
            f"{p['id']}  {p['src']:<10} -> {p['dst']:<4} accept  nat {'enable' if p['nat'] else 'disable'}"
            for p in s["policies"]
        )
        out.append({"title": "Firewall policies", "text": rows})
    if tid == "T-1044":
        out.append(
            {
                "title": "Session helper",
                "text": "SIP ALG: enabled\nphone 101 REGISTER: expires, re-registers\nRTP from phones: 0 packets leaving wan1",
            }
        )
    if tid == "T-1045":
        v = s["vrrp"]
        out.append({"title": "get router info vrrp", "text":
            f"group 10  FGT-A priority {v['primary_priority']}  state MASTER\ngroup 10  FGT-B priority {v['backup_priority']}  state BACKUP\nvrdst: {v['track_ip'] or 'not set'}"})  # fmt: skip
    return out


def view(tid: str) -> dict[str, Any]:
    t = BY_ID[tid]
    s = t["state"]()
    return {
        **{k: t[k] for k in ("id", "priority", "customer", "site", "title", "said")},
        "evidence": evidence(tid, s),
        "fixes": [{k: f[k] for k in ("id", "label", "config")} for f in t["fixes"]],
    }


def test_fix(tid: str, fid: str) -> dict[str, Any]:
    from .network import run_checks

    t = BY_ID[tid]
    chosen = next(f for f in t["fixes"] if f["id"] == fid)
    before = t["state"]()
    after = copy.deepcopy(before)
    chosen["apply"](after)
    results = run_checks(after, t["checks"])
    return {
        "before": run_checks(before, t["checks"]),
        "after": results,
        "passes": all(r["ok"] for r in results),
    }
