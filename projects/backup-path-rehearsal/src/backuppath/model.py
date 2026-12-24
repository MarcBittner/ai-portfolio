"""What the readers extract from vendor configs. Every object keeps the line it came from."""

from __future__ import annotations

from dataclasses import dataclass, field
from ipaddress import IPv4Address, IPv4Interface, IPv4Network


class InputError(ValueError):
    """The visitor's files cannot be used as they are; the message says where and why."""


@dataclass
class Vrrp:
    vrid: int
    vip: IPv4Address | None = None
    priority: int = 100
    line: int = 0
    priority_line: int = 0
    tracks: list[tuple[str, int]] = field(default_factory=list)


@dataclass
class Iface:
    name: str
    line: int = 0
    shut: bool = False
    ip: IPv4Interface | None = None
    standby: IPv4Address | None = None
    ip_mtu: int = 1500
    mtu_line: int = 0
    member_of: str | None = None
    lacp: bool = False
    min_links: int = 1
    # switching
    l2: bool = False
    trunk: bool = False
    pvid: int = 1
    allowed: int = 0  # one bit per VLAN; a wide-open trunk as a set would take 200 kB
    allowed_line: int = 0
    frame_max: int = 9216
    stp_cost: int | None = None
    stp_off: bool = False
    # routing
    parent: str | None = None
    tag: int = 0
    svi: int | None = None
    vrrp: list[Vrrp] = field(default_factory=list)
    ospf_area: str | None = None
    ospf_cost: int | None = None
    ospf_passive: bool = False
    ospf_mtu_check: bool = False
    # filtering
    nameif: str | None = None
    level: int = 0
    acl_in: str | None = None
    acl_in_line: int = 0
    acl_out: str | None = None
    acl_out_line: int = 0

    def carries(self, vlan: int) -> bool:
        return bool(self.allowed >> vlan & 1) if self.trunk else vlan == self.pvid

    def tag_for(self, vlan: int) -> int:
        return 0 if not self.trunk or vlan == self.pvid else vlan


@dataclass
class Static:
    prefix: IPv4Network
    nexthop: IPv4Address | None
    line: int
    iface: str | None = None
    preference: int = 0


@dataclass
class Rule:
    permit: bool
    line: int
    text: str
    proto: str = "ip"
    src: list[IPv4Network] = field(default_factory=list)
    dst: list[IPv4Network] = field(default_factory=list)
    sport: list[tuple[int, int]] = field(default_factory=list)
    dport: list[tuple[int, int]] = field(default_factory=list)

    def matches(self, src: IPv4Address, dst: IPv4Address, proto: str, dport: int, sport: int = 50000) -> bool:
        return (
            (self.proto in ("ip", proto))
            and (not self.src or any(src in n for n in self.src))
            and (not self.dst or any(dst in n for n in self.dst))
            and (not self.dport or any(a <= dport <= b for a, b in self.dport))
            and (not self.sport or any(a <= sport <= b for a, b in self.sport))
        )


@dataclass
class Acl:
    name: str
    line: int
    default_permit: bool
    rules: list[Rule] = field(default_factory=list)


@dataclass
class Term:
    line: int
    protocols: list[str] = field(default_factory=list)
    # (prefix, "exact" | "orlonger" | "longer", line)
    prefixes: list[tuple[IPv4Network, str, int]] = field(default_factory=list)
    prefix_lists: list[str] = field(default_factory=list)
    accept: bool | None = None
    local_pref: int | None = None
    next_hop_self: bool = False
    prepend: int = 0


@dataclass
class BgpGroup:
    name: str
    line: int
    external: bool = True
    peer_as: int | None = None
    local_address: IPv4Address | None = None
    neighbors: dict[IPv4Address, int] = field(default_factory=dict)
    imports: list[str] = field(default_factory=list)
    exports: list[str] = field(default_factory=list)


@dataclass
class Nat:
    kind: str  # static | dynamic | identity
    real_if: str
    mapped_if: str
    real: list[IPv4Network]
    line: int
    mapped: IPv4Address | None = None  # None with "dynamic": the egress interface address
    peer: list[IPv4Network] = field(default_factory=list)


@dataclass
class CryptoEntry:
    seq: int
    line: int
    map_name: str = ""
    acl: str | None = None
    peers: list[IPv4Address] = field(default_factory=list)
    proposals: list[str] = field(default_factory=list)


@dataclass
class Device:
    name: str
    vendor: str  # junos | huawei | asa
    file: str
    lines: list[str]
    ifaces: dict[str, Iface] = field(default_factory=dict)
    statics: list[Static] = field(default_factory=list)
    acls: dict[str, Acl] = field(default_factory=dict)
    unread: list[tuple[int, str]] = field(default_factory=list)
    vlans: set[int] = field(default_factory=lambda: {1})
    vlan_line: int = 0
    is_switch: bool = False
    stp_priority: int = 32768
    stp_line: int = 0
    stp_off: bool = False
    # OSPF
    ospf: bool = False
    ospf_line: int = 0
    ospf_overload: bool = False
    ospf_default: bool = False
    ospf_default_always: bool = False
    ospf_default_line: int = 0
    ospf_import_static: bool = False
    ospf_exports: list[str] = field(default_factory=list)
    ospf_reference: int = 100
    # BGP and policy
    asn: int | None = None
    bgp: dict[str, BgpGroup] = field(default_factory=dict)
    policies: dict[str, list[Term]] = field(default_factory=dict)
    prefix_lists: dict[str, list[tuple[IPv4Network, int]]] = field(default_factory=dict)
    # ASA
    failover: bool = False
    failover_line: int = 0
    stateful: bool = False
    monitored: set[str] = field(default_factory=set)
    nats: list[Nat] = field(default_factory=list)
    crypto: list[CryptoEntry] = field(default_factory=list)
    crypto_if: dict[str, str] = field(default_factory=dict)
    proposals: dict[str, frozenset[str]] = field(default_factory=dict)
    same_level_ok: bool = False

    def by_nameif(self, nameif: str) -> Iface | None:
        return next((i for i in self.ifaces.values() if i.nameif == nameif), None)

    def text(self, line: int) -> str:
        return self.lines[line - 1].strip() if 0 < line <= len(self.lines) else ""


def speed_mbps(name: str) -> int:
    n = name.lower()
    for prefix, mbps in (
        ("100ge", 100_000), ("40ge", 40_000), ("25ge", 25_000), ("10ge", 10_000), ("et-", 100_000), ("xe-", 10_000),
        ("tengig", 10_000), ("fortygig", 40_000), ("hundredgig", 100_000),
    ):  # fmt: skip
        if n.startswith(prefix):
            return mbps
    return 1_000
