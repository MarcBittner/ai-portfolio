"""An invented plant: its zones, the conduits allowed between them, the running firewall and one change ticket."""

from .fortios import Config, apply_change


def ip(text):
    a, b, c, d = (int(part) for part in text.split("."))
    return (a << 24) + (b << 16) + (c << 8) + d


def net(base, size=65536):
    return ((ip(base), ip(base) + size - 1),)


def host(*addresses):
    return tuple((ip(a), ip(a)) for a in addresses)


# key: (label, Purdue level, firewall interface, subnet, level as written on the page)
ZONES = {
    "cloud": ("Cloud VPC", 5, "vpn-cloud", net("172.31.0.0"), "L5"),
    "corp": ("Enterprise IT", 4, "corp", net("10.10.0.0"), "L4"),
    "idmz": ("Industrial DMZ", 3.5, "idmz", net("10.35.0.0", 256), "L3.5"),
    "ops": ("Site operations", 3, "ot-ops", net("10.30.0.0", 256), "L3"),
    "cell": ("Fueling cell", 1, "ot-cell", net("10.20.0.0", 256), "L1-2"),
}

# The safety PLC, 10.20.0.40, is left out on purpose: it is changed at the skid, not over the network.
CONTROLS = host("10.20.0.11", "10.20.0.12", "10.20.0.30")
JUMP, EWS, HISTORIAN = host("10.35.0.10"), host("10.30.0.20"), host("10.30.0.40")
REPLICA, ANALYTICS = host("10.35.0.40"), host("172.31.10.50")

# (name, from zone, to zone, sources, destinations, services)
CONDUITS = (
    ("C1 remote desktop gateway", "corp", "idmz", net("10.10.0.0"), JUMP, ((443, 443),)),
    ("C2 jump host to engineering", "idmz", "ops", JUMP, EWS, ((3389, 3389),)),
    ("C3 PLC programming", "ops", "cell", EWS, CONTROLS,
     ((502, 502), (44818, 44818), (65536 + 2222, 65536 + 2222))),
    ("C4 historian replication", "ops", "idmz", HISTORIAN, REPLICA, ((5450, 5450),)),
    ("C5 replica to cloud", "idmz", "cloud", REPLICA, ANALYTICS, ((443, 443),)),
    ("C6 office to cloud", "corp", "cloud", net("10.10.0.0"), ANALYTICS, ((443, 443),)),
)

# (name, source, destination, protocol, port)
REQUIRED_FLOWS = (
    ("Plant engineer to the jump host", "10.10.20.15", "10.35.0.10", "tcp", 443),
    ("Jump host to the engineering workstation", "10.35.0.10", "10.30.0.20", "tcp", 3389),
    ("Engineering workstation programs the fill PLC", "10.30.0.20", "10.20.0.11", "tcp", 502),
    ("Historian replication to the DMZ replica", "10.30.0.40", "10.35.0.40", "tcp", 5450),
)

TICKET = {
    "id": "CHG-0417",
    "title": "Integrator must update the fill PLC on the fueling skid on Saturday",
    "asks": "The requester wants a direct rule from the integrator's laptop on the office network, "
            "10.10.50.23, to the skid. The need is Modbus, tcp/502, to the fill PLC.",
    # The ticket is met when every hop of at least one path is accepted.
    "paths": (
        ("directly", (("10.10.50.23", "10.20.0.11", "tcp", 502),)),
        ("through the jump host", (
            ("10.10.50.23", "10.35.0.10", "tcp", 443),
            ("10.35.0.10", "10.30.0.20", "tcp", 3389),
            ("10.30.0.20", "10.20.0.11", "tcp", 502),
        )),
    ),
}


def _address(name, value):
    return f' edit "{name}"\n  set subnet {value} 255.255.255.255\n next\n'


def _policy(number, name, src_if, dst_if, src, dst, service, action="accept"):
    return (
        f' edit {number}\n  set name "{name}"\n  set srcintf {src_if}\n  set dstintf {dst_if}\n'
        f"  set srcaddr {src}\n  set dstaddr {dst}\n  set service {service}\n  set action {action}\n next\n"
    )


HOSTS = {
    "h-eng-laptop": "10.10.20.15",
    "h-integrator-laptop": "10.10.50.23",
    "h-jump": "10.35.0.10",
    "h-pi-replica": "10.35.0.40",
    "h-ews": "10.30.0.20",
    "h-historian": "10.30.0.40",
    "h-plc-fill": "10.20.0.11",
    "h-plc-vent": "10.20.0.12",
    "h-skid-hmi": "10.20.0.30",
    "h-safety-plc": "10.20.0.40",
    "h-cloud-analytics": "172.31.10.50",
}

RUNNING = (
    "config firewall address\n"
    + "".join(_address(name, value) for name, value in HOSTS.items())
    + """end
config firewall addrgrp
 edit "grp-jump-users"
  set member "h-eng-laptop"
 next
 edit "grp-ews"
  set member "h-ews"
 next
 edit "grp-skid-control"
  set member "h-plc-fill" "h-plc-vent" "h-skid-hmi"
 next
 edit "grp-fueling-skid"
  set member "h-plc-fill" "h-plc-vent" "h-skid-hmi" "h-safety-plc"
 next
end
config firewall service custom
 edit "MODBUS"
  set tcp-portrange 502
 next
 edit "ENIP"
  set tcp-portrange 44818
  set udp-portrange 2222
 next
 edit "HIST-REPL"
  set tcp-portrange 5450
 next
end
config firewall service group
 edit "ICS-PROG"
  set member "MODBUS" "ENIP"
 next
end
config firewall policy
"""
    + _policy(1, "ENG-TO-JUMP", "corp", "idmz", "grp-jump-users", "h-jump", "HTTPS")
    + _policy(2, "JUMP-TO-EWS", "idmz", "ot-ops", "h-jump", "grp-ews", "RDP")
    + _policy(3, "EWS-TO-SKID", "ot-ops", "ot-cell", "grp-ews", "grp-skid-control", "ICS-PROG")
    + _policy(4, "HIST-TO-REPLICA", "ot-ops", "idmz", "h-historian", "h-pi-replica", "HIST-REPL")
    + _policy(5, "DENY-IT-TO-OT", "corp vpn-cloud", "ot-ops ot-cell", "all", "all", "ALL", "deny")
    + _policy(6, "REPLICA-TO-CLOUD", "idmz", "vpn-cloud", "h-pi-replica", "h-cloud-analytics", "HTTPS")
    + _policy(7, "CORP-TO-CLOUD", "corp", "vpn-cloud", "all", "h-cloud-analytics", "HTTPS")
    + "end\n"
)


def _draft(name, dst_if, dst, service, move=""):
    return f"""config firewall policy
    edit 0
        set name "{name}"
        set srcintf "corp"
        set dstintf "{dst_if}"
        set srcaddr "h-integrator-laptop"
        set dstaddr "{dst}"
        set service "{service}"
        set action accept
    next
{move}end
"""


def drafts(config: Config):
    """The three changes behind the buttons. `edit 0` takes the next free number, so `move` must name it."""
    number = max((p.id for p in config.policies), default=0) + 1
    move = f"    move {number} before 5\n" if any(p.id == 5 for p in config.policies) else ""
    return {
        "requested": _draft("INTEGRATOR-PLC-ACCESS", "ot-cell", "grp-fueling-skid", "ALL", move),
        "below_deny": _draft("INTEGRATOR-PLC-ACCESS", "ot-cell", "grp-fueling-skid", "ALL"),
        "jump_host": _draft("INTEGRATOR-TO-JUMP", "idmz", "h-jump", "HTTPS"),
    }


def baseline() -> Config:
    return apply_change(Config(), RUNNING)
