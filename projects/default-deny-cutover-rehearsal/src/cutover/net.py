"""Addresses, ports and packets as plain integers and ranges."""
import ipaddress
import re
import threading
import time
from dataclasses import dataclass, replace

ALL_PORTS = ((0, 65535),)
ANY = ((0, 2**32 - 1),)
WAVE = re.compile(r"cutover wave (\d+)", re.I)
ADDED = re.compile(r"added for wave (\d+)", re.I)


SECONDS = 5  # processor time for one request
MAX_RULES, MAX_ADDRESSES = 3000, 100_000  # in one file, after its groups are filled in
_work = threading.local()


class InputError(ValueError):
    """The visitor's file cannot be used; the text says where and why."""


def start_clock() -> None:
    _work.since = time.thread_time()


def check_clock() -> None:
    """Stops a request that would keep the server from everybody else. Without a started clock there is no limit."""
    since = getattr(_work, "since", None)
    if since is not None and time.thread_time() - since > SECONDS:
        raise InputError("This takes too long for the demo. Use fewer rules, services or log lines")


def ip(text: str) -> int:
    try:
        return int(ipaddress.IPv4Address(text))
    except ValueError:
        raise InputError(f"{str(text)[:60]!r} is not an IPv4 address") from None


def show(value: int) -> str:
    return str(ipaddress.IPv4Address(value))


def cidr(text: str) -> tuple[int, int]:
    try:
        n = ipaddress.IPv4Network(str(text), strict=True)
    except ValueError as e:
        raise InputError(f"{str(text)[:60]!r} is not a network: {e}") from None
    return int(n.network_address), int(n.broadcast_address)


def masked(address: str, mask: str) -> tuple[int, int]:
    return cidr(f"{address}/{mask}")


def show_range(r: tuple[int, int]) -> str:
    """CIDR when the range is one network, else first-last."""
    lo, hi = r
    nets = list(ipaddress.summarize_address_range(ipaddress.IPv4Address(lo), ipaddress.IPv4Address(hi)))
    if len(nets) == 1:
        return show(lo) if lo == hi else str(nets[0])
    return f"{show(lo)}-{show(hi)}"


def covers(ranges, value: int) -> bool:
    return any(lo <= value <= hi for lo, hi in ranges)


@dataclass(frozen=True)
class Packet:
    src: int
    dst: int
    proto: str
    port: int
    groups: frozenset = frozenset()

    def moved(self, **change) -> "Packet":
        return replace(self, **change)


@dataclass(frozen=True)
class Rule:
    """One line of any of the three rule languages."""
    permit: bool
    proto: str  # tcp, udp, icmp or ip for all
    src: tuple
    dst: tuple
    ports: tuple = ALL_PORTS
    group: str = ""
    log: bool = True
    until: str = ""  # ISO date of a time range, inclusive
    active: bool = True
    wave: int = 0  # the wave that removes this line; 0 stays
    line: int = 0  # line in the file, or priority in Azure
    text: str = ""
    added: int = 0  # the wave this line was written for
    owner: str = ""  # access list or security group that holds the rule

    def alive(self, day: str) -> bool:
        return self.active and not (self.until and day > self.until)

    def matches(self, p: Packet, *, skip: str = "") -> bool:
        return (
            self.proto in ("ip", p.proto)
            and (skip == "src" or covers(self.src, p.src))
            and covers(self.dst, p.dst)
            and (skip == "ports" or self.proto == "ip" or covers(self.ports, p.port))
            and (skip == "group" or not self.group or self.group in p.groups)
        )


def first_match(rules, p: Packet, day: str, wave: int) -> Rule | None:
    return next((r for r in rules if not 0 < r.wave <= wave and r.alive(day) and r.matches(p)), None)
