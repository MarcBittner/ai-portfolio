from dataclasses import dataclass, field
from ipaddress import IPv4Address, IPv4Network

ANY = IPv4Network("0.0.0.0/0")
ANY_SERVICE = ("ip", 0, 65535)

Service = tuple[str, int, int]


@dataclass
class Rule:
    name: str
    action: str
    line: int
    src: list[IPv4Network] = field(default_factory=list)
    dst: list[IPv4Network] = field(default_factory=list)
    services: list[Service] = field(default_factory=list)
    enabled: bool = True
    unknown: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


@dataclass
class Policy:
    rules: list[Rule] = field(default_factory=list)
    unread: list[dict] = field(default_factory=list)

    def skip(self, line: int, text: str, why: str) -> None:
        self.unread.append({"line": line, "text": text.strip(), "why": why})


@dataclass(frozen=True)
class Flow:
    src: IPv4Address
    dst: IPv4Address
    proto: str
    port: int
