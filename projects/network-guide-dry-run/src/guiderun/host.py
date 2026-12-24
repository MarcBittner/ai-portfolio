"""One Linux gateway as far as setup guides touch it: links, addresses, routes, forwarding, nftables, files."""
import ipaddress
import re
import shlex
from dataclasses import dataclass, field

import yaml

from . import trace
from .nft import NftError, Ruleset, Unmodelled, tokens


@dataclass
class Result:
    ok: bool
    output: str = ""
    kind: str = "ran"  # ran, failed or skipped
    received: int | None = None
    trace: object = None
    missing_device: str | None = None


class Refused(Exception):
    def __init__(self, text, device=None):
        super().__init__(text)
        self.device = device


SERVICES = ("nftables", "systemd-networkd", "NetworkManager")
HARMLESS = {"apt", "apt-get", "dnf", "yum", "true", "clear", "whoami", "id", "uname", "hostname", "ls", "ss", "which", "mkdir",
            "chmod", "cd", "dig", "nslookup", "traceroute", "tracepath", "mtr", "tcpdump", "journalctl", "sleep", "exit", "logout"}


class Host:
    uplink_address, uplink_router = "198.51.100.10", "198.51.100.1"

    def __init__(self, uplink="ens3", private="ens4", private_up=False):
        self.uplink, self.private, self.private_up = uplink, private, private_up
        self.files = {}
        self.enabled = set()
        self.boot()

    def boot(self):
        """The state after a start: what the installer set up, and what files on disk say."""
        self.links = {self.uplink: {"up": True, "addresses": [f"{self.uplink_address}/24"]},
                      self.private: {"up": self.private_up, "addresses": []}}
        self.routes = [{"net": "0.0.0.0/0", "via": self.uplink_router, "dev": self.uplink}]
        self.forwarding = False
        self.nft = Ruleset()
        notes = []
        for name, text in sorted(self.files.items()):
            if re.fullmatch(r"/etc/sysctl(\.d/[\w.-]+)?\.conf", name):
                self._sysctl_file(text)
            if re.fullmatch(r"/etc/netplan/[\w.-]+\.ya?ml", name):
                notes += self._netplan(text)
        if "nftables" in self.enabled and "/etc/nftables.conf" in self.files:
            try:
                self.nft.load(self.files["/etc/nftables.conf"], self.links)
            except (NftError, Unmodelled) as e:
                notes.append(f"nftables.service failed: {e}")
        return notes

    # What the packet tracer asks

    def has_address(self, address, dev=None):
        return any(a.split("/")[0] == address for d, x in self.links.items() if dev in (None, d) for a in x["addresses"])

    def address_on(self, dev):
        return next((a.split("/")[0] for a in self.links[dev]["addresses"]), None)

    def _table(self):
        near = [{"net": str(ipaddress.ip_interface(a).network), "dev": d, "src": a.split("/")[0]}
                for d, x in self.links.items() if x["up"] for a in x["addresses"]]
        return near + self.routes

    def route_to(self, address):
        ip = ipaddress.ip_address(address)
        fits = [r for r in self._table() if ip in ipaddress.ip_network(r["net"])]
        return max(fits, key=lambda r: ipaddress.ip_network(r["net"]).prefixlen, default=None)

    # Commands

    def run(self, line, at="gateway"):
        line = re.sub(r"^\s*sudo\s+(-\w+\s+)*", "", line.strip())
        try:
            if "<<" in line.split("\n", 1)[0]:
                return self._heredoc(line)
            words = shlex.split(line, comments=True)
        except ValueError:
            return Result(False, "sh: syntax error: unterminated quoted string", "failed")
        if not words:
            return Result(True)
        try:
            return self._one(words, line, at)
        except Refused as e:
            return Result(False, str(e), "failed", missing_device=e.device)
        except NftError as e:
            return Result(False, str(e), "failed")
        except Unmodelled as e:
            return Result(True, f"Not modelled: {e}.", "skipped")

    def _one(self, w, line, at):
        w[0] = w[0].rsplit("/", 1)[-1]
        if w[0] in ("ping", "nc", "curl"):
            return self._probe(w, at)
        if at != "gateway":
            raise Unmodelled(f"{w[0]} on the app server")
        if any(x in line for x in ("$(", "`", " | ")) or w[0] in ("for", "if", "while"):
            raise Unmodelled("pipes, loops and command substitution")
        if ">" in w or ">>" in w:
            return self._redirect(w)
        if w[0] == "ip":
            return Result(True, self._ip(w[1:]))
        if w[0] == "nft":
            return Result(True, self._nft(line, w))
        if w[0] == "sysctl":
            return Result(True, self._sysctl(w[1:]))
        if w[0] == "cat" and len(w) == 2:
            if w[1] not in self.files:
                raise Refused(f"cat: {w[1]}: No such file or directory")
            return Result(True, self.files[w[1]].rstrip("\n"))
        if w[0] == "systemctl":
            return Result(True, self._systemctl(w[1:]))
        if w[0] == "netplan" and w[1:2] in (["apply"], ["try"]):
            for name, text in sorted(self.files.items()):
                if name.startswith("/etc/netplan/"):
                    for note in self._netplan(text):
                        raise Refused(note)
            return Result(True)
        if w[0] in ("reboot", "shutdown"):
            return Result(True, "\n".join(self.boot()))
        if w[0] == "echo":
            return Result(True, " ".join(w[1:]))
        if w[0] in HARMLESS:
            return Result(True, "Nothing in the network changes.")
        raise Unmodelled(f"the command {w[0]}")

    def _heredoc(self, line):
        head, _, body = line.partition("\n")
        m = re.match(r"^(?:cat\s*>\s*(\S+)\s*<<|cat\s*<<|tee\s+(\S+)(?:\s*>\s*/dev/null)?\s*<<|nft\s+-f\s+-\s*<<)-?\s*"
                     r"['\"]?(\w+)['\"]?\s*(?:>\s*(\S+))?$", head.strip())
        if not m:
            return Result(True, "Not modelled: this kind of here-document.", "skipped")
        lines = body.split("\n")
        if m[3] not in [x.strip() for x in lines]:
            return Result(False, f"sh: here-document is not closed by {m[3]}", "failed")
        text = "\n".join(lines[:[x.strip() for x in lines].index(m[3])]) + "\n"
        if head.strip().startswith("nft"):
            try:
                self.nft.load(text, self.links)
            except NftError as e:
                return Result(False, str(e), "failed")
            except Unmodelled as e:
                return Result(True, f"Not modelled: {e}.", "skipped")
            return Result(True)
        self.files[m[1] or m[2] or m[4] or "/dev/stdout"] = text
        return Result(True)

    def _redirect(self, w):
        mark = ">" if ">" in w else ">>"
        at = w.index(mark)
        if at + 1 >= len(w):
            raise Refused("sh: syntax error: unexpected newline")
        name, command = w[at + 1], w[:at]
        if command[:1] == ["echo"]:
            text = " ".join(x for x in command[1:] if x not in ("-e", "-n")) + "\n"
        elif command == ["nft", "list", "ruleset"]:
            text = self.nft.text() + "\n"
        else:
            raise Unmodelled("this kind of redirect")
        if name == "/proc/sys/net/ipv4/ip_forward":
            self.forwarding = text.strip() != "0"
        else:
            self.files[name] = (self.files.get(name, "") if mark == ">>" else "") + text
        return Result(True)

    def _device(self, name):
        if name not in self.links:
            raise Refused(f"Cannot find device \"{name}\"", name)
        return self.links[name]

    def _ip(self, w):
        brief = "-br" in w or "-brief" in w
        w = [x for x in w if x not in ("-br", "-brief", "-4", "-c", "-color")]
        if not w:
            raise Refused("Usage: ip [ OPTIONS ] OBJECT { COMMAND | help }")
        thing = next((k for k in ("address", "link", "route") if k.startswith(w[0])), None)
        if not thing:
            if w[0] in ("rule", "neigh", "netns", "-6", "tunnel", "vrf", "-s", "-d", "-j"):
                raise Unmodelled(f"ip {w[0]}")
            raise Refused(f"Object \"{w[0]}\" is unknown, try \"ip help\".")
        verb, rest = (w[1], w[2:]) if len(w) > 1 else ("show", [])
        if verb in ("show", "list", "ls", "s", "sh", "l"):
            return self._show(thing, brief, rest)
        return getattr(self, f"_ip_{thing}")(verb, rest)

    def _show(self, thing, brief, rest):
        if thing == "route":
            rows = []
            for r in sorted(self._table(), key=lambda r: r["net"] != "0.0.0.0/0"):
                net = "default" if r["net"] == "0.0.0.0/0" else r["net"].removesuffix("/32")
                via = f" via {r['via']}" if r.get("via") else ""
                rows.append(f"{net}{via} dev {r['dev']}" + (f" proto kernel scope link src {r['src']}" if r.get("src") else ""))
            return "\n".join(rows)
        names = [x for x in rest if x not in ("dev",)]
        for n in names:
            self._device(n)
        out = []
        for name, x in self.links.items():
            if names and name not in names:
                continue
            state = "UP" if x["up"] else "DOWN"
            if brief:
                out.append(f"{name:<16} {state:<14} {' '.join(x['addresses']) if thing == 'address' else ''}".rstrip())
            else:
                out.append(f"{name}: <BROADCAST,MULTICAST{',UP,LOWER_UP' if x['up'] else ''}> mtu 1500 state {state}")
                if thing == "address":
                    out += [f"    inet {a} scope global {name}" for a in x["addresses"]]
        return "\n".join(out)

    def _ip_address(self, verb, w):
        if verb not in ("add", "a", "replace", "del", "delete", "flush") or not w:
            raise Refused(f"Command \"{verb}\" is unknown, try \"ip address help\".")
        if verb == "flush":
            self._device(w[-1])["addresses"] = []
            return ""
        if len(w) < 3 or w[1] != "dev":
            raise Refused(f"Error: either \"local\" is duplicate, or \"{w[1] if len(w) > 1 else 'dev'}\" is a garbage.")
        if len(w) > 3 and w[3] not in ("brd", "broadcast", "label", "scope"):
            raise Refused(f"Error: either \"local\" is duplicate, or \"{w[3]}\" is a garbage.")
        try:
            address = str(ipaddress.IPv4Interface(w[0]))
        except ValueError:
            raise Refused(f"Error: any valid prefix is expected rather than \"{w[0]}\".") from None
        link = self._device(w[2])
        if verb in ("del", "delete"):
            if address not in link["addresses"]:
                raise Refused("Error: ipv4: Address not found.")
            link["addresses"].remove(address)
            self._forget_lost_routes()
        elif address in link["addresses"]:
            if verb != "replace":
                raise Refused("Error: ipv4: Address already assigned.")
        else:
            link["addresses"].append(address)
        return ""

    def _ip_link(self, verb, w):
        if verb != "set":
            raise Unmodelled(f"ip link {verb}")
        w = [x for x in w if x != "dev"]
        if not w:
            raise Refused("Not enough information: \"dev\" argument is required.")
        link = self._device(w[0])
        if w[1:] not in (["up"], ["down"]):
            raise Unmodelled(f"ip link set {' '.join(w[1:])}")
        link["up"] = w[1] == "up"
        if not link["up"]:
            # The kernel throws a link's routes away with it and does not bring them back.
            self.routes = [r for r in self.routes if r["dev"] != w[0]]
        return ""

    def _forget_lost_routes(self):
        near = [ipaddress.ip_network(r["net"]) for r in self._table() if r.get("src")]
        self.routes = [r for r in self.routes if not r.get("via") or any(ipaddress.ip_address(r["via"]) in n for n in near)]

    def _ip_route(self, verb, w):
        if verb not in ("add", "a", "replace", "del", "delete", "change") or not w:
            raise Refused(f"Command \"{verb}\" is unknown, try \"ip route help\".")
        try:
            net = "0.0.0.0/0" if w[0] == "default" else str(ipaddress.IPv4Network(w[0]))
        except ValueError:
            raise Refused(f"Error: any valid prefix is expected rather than \"{w[0]}\".") from None
        given = dict(zip(w[1::2], w[2::2]))
        if set(given) - {"via", "dev", "metric", "proto", "src", "scope"}:
            raise Unmodelled("this kind of route")
        if given.get("metric"):
            raise Unmodelled("routes with a metric")
        same = [r for r in self.routes if r["net"] == net]
        if verb in ("del", "delete"):
            if not same:
                raise Refused("RTNETLINK answers: No such process")
            self.routes.remove(same[0])
            return ""
        dev, via = given.get("dev"), given.get("via")
        if dev:
            self._device(dev)
        if via:
            try:
                hop = next((r for r in self._table() if r.get("src") and
                            ipaddress.IPv4Address(via) in ipaddress.ip_network(r["net"]) and dev in (None, r["dev"])), None)
            except ValueError:
                raise Refused(f"Error: inet address is expected rather than \"{via}\".") from None
            if not hop:
                raise Refused("Error: Nexthop has invalid gateway.")
            dev = hop["dev"]
        if not dev:
            raise Refused("Error: Nexthop device required for non-multipath routes.")
        if not self.links[dev]["up"]:
            raise Refused("Error: Device for nexthop is not up.")
        if same and verb in ("add", "a"):
            raise Refused("RTNETLINK answers: File exists")
        self.routes = [r for r in self.routes if r not in same] + [{"net": net, "via": via, "dev": dev}]
        return ""

    def _nft(self, line, w):
        if "-f" in w:
            name = w[-1]
            if name not in self.files:
                raise Refused(f"Error: Could not open file \"{name}\": No such file or directory")
            self.nft.load(self.files[name], self.links)
            return ""
        # Shell quotes are gone in `w`, and nft reads its arguments joined by blanks.
        return self.nft.command([t for t in tokens(" ".join(w[1:])) if t not in ("-a", "-n")], self.links)

    def _sysctl(self, w):
        if w[:1] in (["--system"], ["-p"]):
            for name, text in sorted(self.files.items()):
                if name.startswith("/etc/sysctl"):
                    self._sysctl_file(text)
            return ""
        out = []
        for part in [x for x in w if not x.startswith("-")]:
            key, _, value = part.partition("=")
            if key.strip() != "net.ipv4.ip_forward":
                raise Unmodelled(f"the setting {key.strip()}")
            if value:
                self.forwarding = value.strip() != "0"
            out.append(f"net.ipv4.ip_forward = {int(self.forwarding)}")
        return "\n".join(out)

    def _sysctl_file(self, text):
        for line in text.splitlines():
            m = re.match(r"^\s*net[./]ipv4[./]ip_forward\s*=\s*(\d+)\s*$", line)
            if m:
                self.forwarding = m[1] != "0"

    def _netplan(self, text):
        if re.search(r"[&*]", text):
            return ["netplan could not read this file."]  # YAML aliases can grow without end.
        try:
            wanted = {}
            for name, x in yaml.safe_load(text)["network"]["ethernets"].items():
                routes = [("default" if r["to"] in ("default", "0.0.0.0/0") else str(ipaddress.IPv4Network(r["to"])),
                           str(ipaddress.IPv4Address(r["via"]))) for r in (x or {}).get("routes", [])]
                wanted[name] = ([str(ipaddress.IPv4Interface(a)) for a in (x or {}).get("addresses", [])], routes)
        except (yaml.YAMLError, KeyError, TypeError, AttributeError, ValueError, RecursionError):
            return ["netplan could not read this file."]
        for name, (addresses, routes) in wanted.items():
            if name in self.links:
                self.links[name]["up"] = True
                self.links[name]["addresses"] += [a for a in addresses if a not in self.links[name]["addresses"]]
                for net, via in routes:
                    try:
                        self._ip_route("replace", [net, "via", via, "dev", name])
                    except Refused as e:
                        return [f"netplan: {e}"]
        return []

    def _systemctl(self, w):
        now = "--now" in w
        w = [x for x in w if not x.startswith("-")]
        if len(w) < 2:
            raise Unmodelled(f"systemctl {' '.join(w)}")
        unit = w[1].removesuffix(".service")
        if unit not in SERVICES:
            raise Unmodelled(f"the service {unit}")
        if w[0] in ("enable", "disable"):
            (self.enabled.add if w[0] == "enable" else self.enabled.discard)(unit)
        if unit == "nftables" and (now or w[0] in ("start", "restart", "reload")):
            self.nft.command(["flush", "ruleset"], self.links)
            self.nft.load(self.files.get("/etc/nftables.conf", ""), self.links)
        return ""

    def _probe(self, w, at):
        plain, count, i = [], None, 1
        while i < len(w):
            if w[0] == "ping" and w[i] in ("-c", "-W", "-w", "-i", "-s", "-I"):
                if w[i] == "-c" and i + 1 < len(w):
                    count = int(w[i + 1]) if w[i + 1].isdigit() else None
                i += 2
                continue
            if w[i] == "-w" or w[i] in ("-m", "--max-time", "-o"):
                i += 2
                continue
            if not w[i].startswith("-"):
                plain.append(w[i])
            i += 1
        proto, port = "icmp", None
        target = plain[0] if plain else ""
        if w[0] == "curl":
            m = re.match(r"^(?:(https?)://)?([\d.]+)(?::(\d+))?(?:/.*)?$", target)
            if not m:
                raise Unmodelled("curl to a name")
            proto, target, port = "tcp", m[2], int(m[3] or (443 if m[1] == "https" else 80))
        elif w[0] == "nc":
            if len(plain) != 2 or not plain[1].isdigit():
                raise Unmodelled("this use of nc")
            proto, port = "tcp", int(plain[1])
        try:
            ipaddress.IPv4Address(target)
        except ValueError:
            raise Unmodelled(f"{w[0]} to a name instead of an address") from None
        t = (trace.from_app if at == "app" else trace.from_gateway)(self, target, proto, port)
        if w[0] == "ping":
            n = min(count or 4, 100)
            got = n if t.ok else 0
            text = "ping: connect: Network is unreachable" if t.reason == "no-route" and at == "gateway" else \
                f"{n} packets transmitted, {got} received, {0 if got else 100}% packet loss"
            return Result(t.ok, text, "ran", got, t)
        text = (f"Connection to {target} {port} port [tcp/*] succeeded!" if w[0] == "nc" else "HTTP/1.1 200 OK") if t.ok else \
            f"{w[0]}: connection to {target} port {port} timed out"
        return Result(t.ok, text, "ran", None, t)


@dataclass
class Machine:
    """Who runs the guide, on what."""
    name: str
    uplink: str
    private: str
    private_up: bool
    console: bool
    notes: list = field(default_factory=list)

    def host(self):
        return Host(self.uplink, self.private, self.private_up)
