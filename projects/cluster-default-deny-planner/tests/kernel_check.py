"""Compares this tool's reading of nftables rules with a real Linux kernel.

Writes random rule files, loads each with `nft` in a network namespace of its own, sends new packets from
random addresses to random ports, and asks the kernel which ones came through. Needs root, nft and ip.
Run: python tests/kernel_check.py [files] [seed]
"""
import json
import random
import shutil
import socket
import struct
import subprocess as sp
import sys
import time
from ipaddress import IPv4Address, IPv4Network
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from defaultdeny.nft import Box, follow, read_rules  # noqa: E402

HOST = "10.20.1.11"
NETS = ["10.20.0.0/16", "10.20.1.0/24", "10.20.0.2", "10.20.0.5", "10.20.1.12-10.20.1.40", "10.8.0.0/16", "0.0.0.0/1", "192.168.7.0/25"]
PORTS = ["22", "6818", "1024-65535", "32768-60999", "60001-60400", "9100", "0-1023", "8888", "61001-65535"]


def can_run() -> bool:
    if not (shutil.which("nft") and shutil.which("ip")):
        return False
    return sp.run(["unshare", "-n", "nft", "list", "ruleset"], capture_output=True).returncode == 0


def a_file(rnd: random.Random) -> str:
    def group(values):
        """A list for one test. Ranges that overlap are refused by nft inside one list, so a few single ones are taken."""
        return rnd.choice(values)

    def test():
        no = rnd.choice(["", "", "", "!= "])
        kind = rnd.choice(["src", "src", "set", "port", "port", "portset", "state", "iface", "dst", "proto", "list"])
        return {
            "src": f"ip saddr {no}{group(NETS)}", "set": f"ip saddr {no}@some", "port": f"{rnd.choice(['tcp', 'udp', 'th'])} dport {no}{group(PORTS)}",
            "portset": f"udp dport {no}@ports", "state": rnd.choice(["ct state established,related", "ct state new", "ct state invalid"]),
            "iface": rnd.choice(['iif "lo"', 'iifname "eth0"', 'iifname != "lo"']), "dst": f"ip daddr {no}{rnd.choice([HOST, '10.20.1.12'])}",
            "proto": f"meta l4proto {no}{rnd.choice(['tcp', 'udp', '{ tcp, udp }'])}", "list": "udp dport { 22, 9100, 29500-29600 }",
        }[kind]

    def rules(n, ends):
        out = []
        for _ in range(n):
            tests = [test() for _ in range(rnd.randint(0 if ends == ["log"] else 1, 2))]
            if sum("dport" in t or "l4proto" in t for t in tests) > 1:
                tests = tests[:1]
            out.append(" ".join([*tests, rnd.choice(["", "counter"]), rnd.choice(ends)]).replace("  ", " ").strip())
        return "\n        ".join(out)

    return f"""flush ruleset
define far = 10.8.0.0/16
table inet filter {{
    set some {{ type ipv4_addr; flags interval; elements = {{ {", ".join(rnd.sample(["10.20.0.2", "10.20.1.12-10.20.1.40", "10.8.0.0/16", "172.16.0.0/12"], 2))} }} }}
    set ports {{ type inet_service; flags interval; elements = {{ {", ".join(rnd.sample(["22", "6818", "9100-9400", "40000-50000"], 2))} }} }}
    chain deep {{
        {rules(rnd.randint(1, 3), ["accept", "drop", "return"])}
    }}
    chain side {{
        {rules(rnd.randint(1, 3), ["accept", "drop", "return", "jump deep", "goto deep"])}
    }}
    chain input {{
        type filter hook input priority filter; policy {rnd.choice(["drop", "drop", "accept"])};
        {rules(rnd.randint(2, 6), ["accept", "accept", "drop", "reject", "jump side", "goto side", "return"])}
        ip saddr $far udp dport 5000-5999 {rnd.choice(["accept", "drop"])}
    }}
    chain second {{
        type filter hook input priority 10; policy accept;
        {rules(1, ["drop"])}
    }}
}}
"""


PROBE = """table inet probe {
    set seen { type ipv4_addr . inet_service; size 65535; flags dynamic; }
    chain seen { type filter hook input priority 300; policy accept;
        udp dport 0-65535 add @seen { ip saddr . udp dport }
    }
}
"""


def packets(rnd: random.Random, n: int) -> set[tuple[str, int]]:
    out = set()
    while len(out) < n:
        near = rnd.choice(NETS)
        if "-" in near:
            ip = int(IPv4Address(near.split("-")[0])) + rnd.randint(0, 30)
        else:
            net = IPv4Network(near)
            ip = int(net[0]) + rnd.randrange(net.num_addresses)
        if str(IPv4Address(ip)) == HOST or IPv4Address(ip).is_loopback or IPv4Address(ip).is_multicast or ip < 2**24:
            continue
        lo, _, hi = rnd.choice([*PORTS, "0-65535"]).partition("-")
        port = rnd.choice([int(lo), int(hi or lo), rnd.randint(int(lo), int(hi or lo))])
        if port:
            out.add((str(IPv4Address(ip)), port))
    return out


def raw(src: str, port: int, mac: bytes, sport: int) -> bytes:
    udp = struct.pack(">HHHH", sport, port, 9, 0) + b"x"
    head = struct.pack(">BBHHHBBH4s4s", 0x45, 0, 20 + len(udp), 0, 0, 64, 17, 0, socket.inet_aton(src), socket.inet_aton(HOST))
    total = sum(struct.unpack(">10H", head))
    total = (total & 0xFFFF) + (total >> 16)
    total = (total & 0xFFFF) + (total >> 16)
    return mac + b"\x02\x00\x00\x00\x00\x01\x08\x00" + head[:10] + struct.pack(">H", 0xFFFF - total) + head[12:] + udp


def inside(files: int, seed: int) -> None:
    """Runs in the new namespace."""
    def sh(cmd):
        sp.run(cmd, shell=True, check=True)

    sh("ip link set lo up; ip link add eth0 type veth peer name far0; ip link set far0 up; ip link set eth0 up; "
       f"ip addr add {HOST}/16 dev eth0; ip route add default dev eth0; for f in all eth0 default; do echo 0 > /proc/sys/net/ipv4/conf/$f/rp_filter; done")
    mac = bytes.fromhex(json.loads(sp.run(["ip", "-j", "link", "show", "eth0"], capture_output=True, text=True).stdout)[0]["address"].replace(":", ""))
    s = socket.socket(socket.AF_PACKET, socket.SOCK_RAW)
    s.bind(("far0", 0))
    host = int(IPv4Address(HOST))
    agreed = passed = refused = 0
    for k in range(files):
        rnd = random.Random(seed * 100_000 + k)
        text = a_file(rnd)
        loaded = sp.run(["nft", "-f", "-"], input=text + PROBE, text=True, capture_output=True)
        if loaded.returncode:
            refused += 1
            continue
        sent = packets(rnd, 150)
        for src, port in sent:
            s.send(raw(src, port, mac, 40000 + k % 20000))
        time.sleep(0.02)
        found = json.loads(sp.run(["nft", "-j", "list", "set", "inet", "probe", "seen"], capture_output=True, text=True, check=True).stdout)
        elements = next(x["set"] for x in found["nftables"] if "set" in x).get("elem", [])
        came = {tuple((e["elem"]["val"] if "elem" in e else e)["concat"]) for e in elements}
        rules = read_rules(text)
        for src, port in sent:
            ip = int(IPv4Address(src))
            [end] = follow(rules, host, Box(((ip, ip),), ((port, port),), "udp", "eth0"))
            if end.accepted != ((src, port) in came):
                print(text)
                sys.exit(f"DIFFERENT: {src} to udp {port}: this tool says {'accept' if end.accepted else 'drop'} on line {end.line}, the kernel does not")
            agreed += 1
            passed += end.accepted
    print(f"{files - refused} rule files, {agreed} packets, {passed} let in by both, 0 differences ({refused} files refused by nft itself)")


if __name__ == "__main__":
    if "--inside" in sys.argv:
        inside(int(sys.argv[2]), int(sys.argv[3]))
    elif not can_run():
        sys.exit("This check needs root, nft and ip.")
    else:
        n, seed = (sys.argv[1:] + ["60", "1"][len(sys.argv) - 1:])[:2]
        sys.exit(sp.run(["unshare", "-n", sys.executable, __file__, "--inside", n, seed]).returncode)
