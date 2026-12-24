from dataclasses import dataclass, field
from ipaddress import IPv4Address, IPv4Interface, IPv4Network


class InputError(ValueError):
    """The reader's text cannot be used. The message says where and why."""


@dataclass
class Prop:
    """One IKE or ESP proposal. Each list holds the alternatives offered for that transform."""
    name: str
    line: int
    enc: list[str] = field(default_factory=list)
    integ: list[str] = field(default_factory=list)
    prf: list[str] = field(default_factory=list)
    dh: list[int] = field(default_factory=list)
    auth: str | None = None
    life: tuple[int, int] | None = None


@dataclass
class Trust:
    """A Cisco trustpoint or a Junos ca-profile."""
    label: str
    line: int
    mode: str = "none"  # strict, soft (continues when the download fails) or none
    url: str | None = None


@dataclass
class Vpn:
    name: str
    line: int
    peer: IPv4Address | None = None
    local_ip: IPv4Address | None = None
    iface: str = ""
    version: int | None = None
    ike: list[Prop] = field(default_factory=list)
    esp: list[Prop] = field(default_factory=list)
    pfs: int | None = None
    pfs_line: int = 0
    ike_life: tuple[int, int] = (86400, 0)
    esp_life: tuple[int, int] = (3600, 0)
    auth_local: str | None = None
    auth_remote: str | None = None
    auth_line: int = 0
    local_id: str | None = None
    remote_id: str | None = None
    cert: str | None = None
    cert_line: int = 0
    trust: list[tuple[str, int]] = field(default_factory=list)
    mtu: int | None = None
    mtu_line: int = 0
    # Names in the vendor's config that the change commands need.
    names: dict[str, str] = field(default_factory=dict)


@dataclass
class Iface:
    name: str
    line: int
    addr: IPv4Interface | None = None
    acl: str | None = None


@dataclass
class Device:
    vendor: str
    hostname: str = ""
    ifaces: dict[str, Iface] = field(default_factory=dict)
    routes: list[tuple[IPv4Network, str, int]] = field(default_factory=list)
    hosts: dict[str, str] = field(default_factory=dict)
    vpns: list[Vpn] = field(default_factory=list)
    trusts: dict[str, Trust] = field(default_factory=dict)
    # Black-side entries: (action, text, line) from the ACL or the zone.
    acls: dict[str, list[tuple[str, int]]] = field(default_factory=dict)
    zones: dict[str, list[tuple[str, int]]] = field(default_factory=dict)
    zone_of: dict[str, str] = field(default_factory=dict)
    clear_mgmt: list[tuple[str, int]] = field(default_factory=list)
    unread: list[tuple[str, int]] = field(default_factory=list)
    warnings: list[tuple[str, int]] = field(default_factory=list)

    def owns(self, ip: IPv4Address) -> bool:
        return any(i.addr and i.addr.ip == ip for i in self.ifaces.values())

    def iface_with(self, ip: IPv4Address | None) -> Iface | None:
        return next((i for i in self.ifaces.values() if i.addr and i.addr.ip == ip), None)
