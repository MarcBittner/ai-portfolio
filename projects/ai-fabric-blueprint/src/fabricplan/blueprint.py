"""Turns a sized fabric into the port map, parts list, addressing and switch configuration."""
from __future__ import annotations

import csv
import io
import ipaddress
import math
from dataclasses import dataclass
from functools import lru_cache

from .topology import GPUS_PER_SERVER, Fabric, Spec, divisors, size

FRONT_SPEED = 200
FRONT_UPLINK_SPEED = 400
FRONT_SERVERS_PER_PAIR = 48
FRONT_UPLINKS = 8
FRONT_LEAF_RADIX = 64
FRONT_SPINE_RADIX = 128
FRONT_LEAF_SWITCH = "Ethernet leaf, 64-port (200G down, 400G up)"
FRONT_SPINE_SWITCH = "Ethernet spine, 128 x 400G"
FRONT_NIC = "2 x 200G Ethernet (BlueField-3 class)"
SPARE_PCT = 5


@dataclass(frozen=True)
class Link:
    fabric: str  # "backend" or "frontend"
    a: str
    a_port: str
    b: str
    b_port: str
    speed: int
    run_m: int

    @property
    def media(self) -> str:
        if self.run_m <= 3:
            return "DAC"
        if self.run_m <= 30:
            return "AOC"
        return "optics + MPO trunk"


def server_name(i: int) -> str:
    return f"gpu-{i + 1:04d}"


def leaf_name(f: Fabric, index: int) -> str:
    pod = index // f.leaves_per_pod
    local = index % f.leaves_per_pod
    if f.spec.design == "rail":
        unit, rail = divmod(local, GPUS_PER_SERVER)
        return f"p{pod + 1}-leaf-u{unit + 1:02d}-r{rail + 1}"
    return f"p{pod + 1}-leaf-{local + 1:03d}"


def spine_name(pod: int, s: int) -> str:
    return f"p{pod + 1}-spine-{s + 1:02d}"


def core_name(c: int) -> str:
    return f"core-{c + 1:03d}"


def frontend_counts(f: Fabric) -> tuple[int, int]:
    pairs = math.ceil(f.servers / FRONT_SERVERS_PER_PAIR)
    leaves = 2 * pairs
    spines = next(s for s in divisors(FRONT_UPLINKS) if s >= 2 and leaves * (FRONT_UPLINKS // s) <= FRONT_SPINE_RADIX)
    return leaves, spines


@lru_cache(maxsize=1)
def build(spec: Spec) -> tuple[Fabric, tuple[Link, ...]]:
    f = size(spec)
    p = f.platform
    links: list[Link] = []

    for i in range(f.servers):
        unit, pos = divmod(i, f.servers_per_unit)
        for nic in range(GPUS_PER_SERVER):
            if spec.design == "rail":
                leaf, port = unit * GPUS_PER_SERVER + nic, pos + 1
            else:
                leaf, port = unit, pos * GPUS_PER_SERVER + nic + 1
            links.append(Link("backend", server_name(i), f"rail{nic + 1}", leaf_name(f, leaf), f"1/{port}",
                              p.speed, spec.host_run_m))

    spine_next: dict[str, int] = {}

    def take(device: str) -> str:
        spine_next[device] = spine_next.get(device, 0) + 1
        return f"1/{spine_next[device]}"

    for leaf in range(f.leaves):
        pod = leaf // f.leaves_per_pod
        for n in range(f.up):
            spine = spine_name(pod, n % f.spines_per_pod)
            links.append(Link("backend", leaf_name(f, leaf), f"1/{f.down + n + 1}", spine, take(spine),
                              p.speed, spec.uplink_run_m))
    if f.tiers == 3:
        for pod in range(f.pods):
            for s in range(f.spines_per_pod):
                for n in range(f.leaves_per_pod):
                    core = core_name(s * f.core_group + n % f.core_group)
                    links.append(Link("backend", spine_name(pod, s), f"1/{p.radix // 2 + n + 1}", core, take(core),
                                      p.speed, spec.uplink_run_m))

    fleaves, fspines = frontend_counts(f)
    for i in range(f.servers):
        pair, pos = divmod(i, FRONT_SERVERS_PER_PAIR)
        for side in range(2):
            links.append(Link("frontend", server_name(i), f"front{side + 1}", f"fe-leaf-{2 * pair + side + 1:02d}",
                              f"1/{pos + 1}", FRONT_SPEED, spec.host_run_m))
    for leaf in range(fleaves):
        for n in range(FRONT_UPLINKS):
            spine = f"fe-spine-{n % fspines + 1:02d}"
            links.append(Link("frontend", f"fe-leaf-{leaf + 1:02d}", f"1/{FRONT_SERVERS_PER_PAIR + n + 1}", spine,
                              take(spine), FRONT_UPLINK_SPEED, spec.uplink_run_m))
    return f, tuple(links)


def devices(spec: Spec) -> list[str]:
    _, links = build(spec)
    names = {link.b for link in links} | {link.a for link in links if not link.a.startswith("gpu-")}
    return sorted(names, key=lambda n: (n.startswith("fe-"), "leaf" not in n, "spine" not in n, n))


def links_of(spec: Spec, device: str) -> list[Link]:
    _, links = build(spec)
    return [x for x in links if device in (x.a, x.b)]


def local_view(links: list[Link], device: str) -> list[tuple[str, str, str, Link]]:
    """(local port, neighbour, neighbour port, link) as seen from one device, in port order."""
    rows = [
        (x.a_port, x.b, x.b_port, x) if x.a == device else (x.b_port, x.a, x.a_port, x)
        for x in links
    ]
    return sorted(rows, key=lambda r: [int(n) if n.isdigit() else n for n in r[0].replace("/", " ").split()])


def port_map_csv(spec: Spec) -> str:
    _, links = build(spec)
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(["fabric", "a_device", "a_port", "b_device", "b_port", "speed_gbps", "run_m", "media"])
    w.writerows([x.fabric, x.a, x.a_port, x.b, x.b_port, x.speed, x.run_m, x.media] for x in links)
    return out.getvalue()


def bill_of_materials(spec: Spec) -> list[dict]:
    f, links = build(spec)
    p = f.platform
    fleaves, fspines = frontend_counts(f)
    rows: list[dict] = []

    def add(fabric: str, part: str, qty: int, spare: bool = False) -> None:
        if qty:
            rows.append({"fabric": fabric, "part": part, "quantity": qty,
                         "spares": math.ceil(qty * SPARE_PCT / 100) if spare else 0})

    add("backend", f"Switch: {p.switch}", f.leaves + f.spines + f.cores)
    add("backend", f"NIC: {p.nic}", f.servers * GPUS_PER_SERVER, spare=True)
    add("frontend", f"Switch: {FRONT_LEAF_SWITCH}", fleaves)
    add("frontend", f"Switch: {FRONT_SPINE_SWITCH}", fspines)
    add("frontend", f"NIC: {FRONT_NIC}", f.servers)
    counts: dict[tuple[str, int, str], int] = {}
    for x in links:
        key = (x.fabric, x.speed, x.media)
        counts[key] = counts.get(key, 0) + 1
    for (fabric, speed, media), n in sorted(counts.items()):
        if media == "optics + MPO trunk":
            add(fabric, f"Transceiver: {speed}G single-mode OSFP/QSFP", 2 * n, spare=True)
            add(fabric, f"Cable: MPO trunk for {speed}G links", n, spare=True)
        else:
            add(fabric, f"Cable: {speed}G {media}", n, spare=True)
    return rows


def addressing(spec: Spec) -> dict:
    """RoCEv2: routed to the host with eBGP (RFC 7938 numbering). InfiniBand: the subnet manager owns it."""
    f, _ = build(spec)
    if f.platform.transport == "infiniband":
        return {
            "backend": [
                {"item": "Addressing", "value": "LIDs, assigned by the subnet manager; no IP routing in the fabric"},
                {"item": "Subnet manager", "value": "UFM on two management nodes, one active and one standby"},
                {"item": "Routing engine", "value": "up/down or fat-tree aware engine, adaptive routing on"},
                {"item": "Partitions", "value": "one P_Key per tenant cluster"},
            ],
            "frontend": frontend_addressing(),
        }
    return {
        "backend": [
            {"item": "Switch loopbacks", "value": "10.0.0.0/16, one /32 a switch"},
            {"item": "Switch-to-switch links", "value": "10.64.0.0/11, one /31 a link"},
            {"item": "Server NIC links", "value": "10.128.0.0/11, one /31 a NIC; /31 index follows server then rail"},
            {"item": "ASNs", "value": "leaf: one each from 4200100000; spines: one a pod from 4200000100; "
                                      "core: 4200000000"},
            {"item": "ECMP", "value": "all equal paths installed (maximum-paths 128), adaptive routing on"},
            {"item": "Lossless class", "value": "DSCP 26 to priority 3 with PFC and ECN; CNP on DSCP 48, strict"},
        ],
        "frontend": frontend_addressing(),
    }


def frontend_addressing() -> list[dict]:
    return [
        {"item": "Underlay", "value": "eBGP, loopbacks in 10.1.0.0/24, /31 links in 10.2.0.0/20"},
        {"item": "Overlay", "value": "EVPN/VXLAN; VNI 10100 tenant, 10200 storage, 10300 management"},
        {"item": "Server attachment", "value": "2 x 200G to a leaf pair with EVPN multihoming"},
    ]


def switch_config(spec: Spec, device: str) -> str:
    """FRR-style BGP configuration for one backend switch of a RoCEv2 fabric."""
    f, links = build(spec)
    if f.platform.transport != "rocev2":
        raise ValueError("InfiniBand switches are configured by the subnet manager, not by BGP")
    leaves = [leaf_name(f, i) for i in range(f.leaves)]
    switches = leaves + [spine_name(p, s) for p in range(f.pods) for s in range(f.spines_per_pod)]
    switches += [core_name(c) for c in range(f.cores)]
    if device not in switches:
        raise ValueError(f"{device} is not a backend switch")

    def asn(name: str) -> int:
        if name.startswith("core"):
            return 4200000000
        if "spine" in name:
            return 4200000100 + int(name.split("-")[0][1:]) - 1
        return 4200100000 + leaves.index(name)

    p2p_base = int(ipaddress.ip_address("10.64.0.0"))
    host_base = int(ipaddress.ip_address("10.128.0.0"))
    loop = ipaddress.ip_address("10.0.0.1") + switches.index(device)
    interfaces, neighbors = [], []
    fabric_no = 0
    for x in links:
        if x.fabric != "backend":
            continue
        is_host = x.a.startswith("gpu-")
        if not is_host:
            fabric_no += 1
        if device not in (x.a, x.b):
            continue
        if is_host:
            server = int(x.a.split("-")[1]) - 1
            nic = int(x.a_port.removeprefix("rail")) - 1
            addr = ipaddress.ip_address(host_base + 2 * (server * GPUS_PER_SERVER + nic))
            interfaces.append((x.b_port, addr, f"{x.a} {x.a_port}"))
            continue
        low = ipaddress.ip_address(p2p_base + 2 * (fabric_no - 1))
        mine, theirs = (low, low + 1) if x.a == device else (low + 1, low)
        port, peer, peer_port = (x.a_port, x.b, x.b_port) if x.a == device else (x.b_port, x.a, x.a_port)
        interfaces.append((port, mine, f"{peer} {peer_port}"))
        neighbors.append((theirs, asn(peer), peer))

    lines = [f"hostname {device}", "!", "interface lo", f" ip address {loop}/32"]
    for port, addr, desc in sorted(interfaces, key=lambda r: int(r[0].split("/")[1])):
        lines += ["!", f"interface Ethernet{port}", f" description {desc}", f" ip address {addr}/31", " mtu 9216"]
    lines += ["!", f"router bgp {asn(device)}", f" bgp router-id {loop}", " bgp bestpath as-path multipath-relax",
              " no bgp ebgp-requires-policy"]
    for addr, remote, peer in neighbors:
        lines += [f" neighbor {addr} remote-as {remote}", f" neighbor {addr} description {peer}"]
    lines += [" address-family ipv4 unicast", f"  network {loop}/32", "  redistribute connected",
              "  maximum-paths 128", " exit-address-family", "!"]
    return "\n".join(lines) + "\n"


def ansible_inventory(spec: Spec) -> str:
    names = [n for n in devices(spec) if not n.startswith("gpu-")]
    groups: dict[str, list[str]] = {}
    for n in names:
        role = "core" if n.startswith("core") else "spine" if "spine" in n else "leaf"
        groups.setdefault(f"{'frontend' if n.startswith('fe-') else 'backend'}_{role}", []).append(n)
    lines = ["all:", "  children:"]
    for group, hosts in sorted(groups.items()):
        lines += [f"    {group}:", "      hosts:"] + [f"        {h}:" for h in hosts]
    return "\n".join(lines) + "\n"
