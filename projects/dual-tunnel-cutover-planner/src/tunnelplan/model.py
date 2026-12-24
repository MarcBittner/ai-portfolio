"""The vendor-neutral view both config readers produce."""

import ipaddress
from dataclasses import dataclass, field


class ConfigError(ValueError):
    pass


@dataclass
class Tunnel:
    name: str
    local: str | None = None
    peer: str | None = None
    vrf: str | None = None
    out_if: str | None = None
    ike: list = field(default_factory=list)
    esp: list = field(default_factory=list)
    pfs: int | None = None
    auth_local: str | None = None
    auth_remote: set = field(default_factory=set)
    ike_life: int = 86400
    child_life: int = 3600
    mtu: int | None = None
    gre: bool = False
    df_copied: bool = True
    shutdown: bool = False
    problems: list = field(default_factory=list)


@dataclass
class Interface:
    name: str
    ip: str | None = None
    prefix: int = 32
    vrf: str | None = None
    mtu: int = 1500


@dataclass
class Route:
    network: str
    vrf: str | None
    target: str | None
    next_hop: str | None = None
    distance: int = 1


@dataclass
class View:
    vendor: str
    hostname: str | None
    interfaces: dict
    tunnels: dict
    routes: list
    can_revert: bool = True
    notes: list = field(default_factory=list)


def tidy(view):
    """A half-written statement becomes a named problem on its tunnel, not a value nobody can compare."""
    for t in view.tunnels.values():
        for end in ("local", "peer"):
            value = getattr(t, end)
            if value and not _is_address(value):
                t.problems.append(f"{t.name}: '{value}' is not an IPv4 address")
                setattr(t, end, None)
        t.auth_local = t.auth_local or "no method"
        t.auth_remote = {a or "no method" for a in t.auth_remote} or {"no method"}
        for i in t.ike:
            i.encr = {e or "none" for e in i.encr}
    for r in view.routes:
        if r.next_hop and not _is_address(r.next_hop) or not _is_network(r.network):
            raise ConfigError(f"cannot read the route to '{r.network}'")
    return view


def _is_address(text):
    try:
        return bool(ipaddress.IPv4Address(text))
    except ValueError:
        return False


def _is_network(text):
    try:
        return bool(ipaddress.IPv4Network(text))
    except ValueError:
        return False
