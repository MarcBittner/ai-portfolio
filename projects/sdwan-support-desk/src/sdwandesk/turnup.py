"""New-site turn-up: validate the order, then write the FortiOS configuration for it."""

from __future__ import annotations

import ipaddress
import re
from typing import Any

from pydantic import BaseModel, Field


class Order(BaseModel):
    site: str = Field(max_length=40)
    peer_ip: str = Field(max_length=40)
    local_as: int
    carrier_as: int
    office: str = Field(max_length=40)
    voice: str = Field(max_length=40)
    guest: str = Field(max_length=40)
    upload_mbps: int
    voice_mbps: int


SAMPLE = Order(
    site="Akron clinic", peer_ip="203.0.113.9", local_as=65030, carrier_as=64500,
    office="10.30.10.0/24", voice="10.30.20.0/24", guest="10.30.10.128/25",
    upload_mbps=50, voice_mbps=80,
)  # fmt: skip


def check(o: Order) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []

    def add(label: str, ok: bool, why: str = "") -> None:
        out.append({"label": label, "ok": ok, "why": why})

    add("Site name is letters, numbers, spaces and hyphens",
        bool(re.fullmatch(r"[A-Za-z0-9 \-]{2,40}", o.site)))  # fmt: skip
    nets = {}
    for name in ("office", "voice", "guest"):
        try:
            net = ipaddress.ip_network(getattr(o, name), strict=True)
            ok = net.version == 4 and net.is_private and 16 <= net.prefixlen <= 30
            add(f"{name.title()} subnet is a private IPv4 network", ok, str(net))
            if ok:
                nets[name] = net
        except ValueError as e:
            add(f"{name.title()} subnet is a private IPv4 network", False, str(e))
    names = list(nets)
    clashes = [
        f"{a} {nets[a]} overlaps {b} {nets[b]}"
        for i, a in enumerate(names)
        for b in names[i + 1 :]
        if nets[a].overlaps(nets[b])
    ]
    add("No two subnets overlap", not clashes and len(nets) == 3, "; ".join(clashes))
    try:
        ipaddress.IPv4Address(o.peer_ip)
        add("Carrier peer is an IPv4 address", True, o.peer_ip)
    except ValueError as e:
        add("Carrier peer is an IPv4 address", False, str(e))
    add("Our AS is a private AS number (64512 to 65534)", 64512 <= o.local_as <= 65534)
    add("Carrier AS is valid and differs from ours",
        0 < o.carrier_as < 4294967295 and o.carrier_as != o.local_as)  # fmt: skip
    add("Voice reservation fits inside the upload speed",
        0 < o.voice_mbps < o.upload_mbps <= 10000,
        f"{o.voice_mbps} of {o.upload_mbps} Mbps")  # fmt: skip
    return out


def config(o: Order) -> str:
    lines = [f"# {o.site}: turn-up configuration", "config system interface"]
    for name in ("office", "voice", "guest"):
        net = ipaddress.ip_network(getattr(o, name))
        lines += [f'  edit "{name}"', f"    set ip {net.network_address + 1} {net.netmask}",
                  "    set allowaccess ping", "  next"]  # fmt: skip
    lines += ["end", "", "config router bgp", f"  set as {o.local_as}", "  config neighbor",
              f'    edit "{o.peer_ip}"', f"      set remote-as {o.carrier_as}", "    next", "  end", "end",
              "", "config firewall shaper traffic-shaper", '  edit "voice-guaranteed"',
              f"    set guaranteed-bandwidth {o.voice_mbps * 1000}",
              f"    set maximum-bandwidth {o.upload_mbps * 1000}", "    set priority high", "  next", "end",
              "", "config firewall policy"]  # fmt: skip
    for i, name in enumerate(("office", "voice", "guest"), 1):
        lines += [f"  edit {i}", f'    set name "{name}-out"', f'    set srcintf "{name}"',
                  '    set dstintf "virtual-wan-link"', '    set srcaddr "all"', '    set dstaddr "all"',
                  '    set schedule "always"', '    set service "ALL"', "    set action accept",
                  "    set nat enable"]  # fmt: skip
        if name == "voice":
            lines.append('    set traffic-shaper "voice-guaranteed"')
        lines.append("  next")
    return "\n".join([*lines, "end"])


def plan(o: Order) -> dict[str, Any]:
    checks = check(o)
    ok = all(c["ok"] for c in checks)
    return {"checks": checks, "ok": ok, "config": config(o) if ok else None}
