"""Azure network security group rules, read from a Terraform plan and applied to one connection."""

from dataclasses import dataclass, field
from functools import cached_property
from ipaddress import ip_network

VNET, INTERNET, ANY = "virtualnetwork", "internet", "*"


@dataclass(frozen=True)
class Flow:
    direction: str
    source: object
    target: object
    port: int


@dataclass
class Rule:
    name: str
    priority: int
    direction: str
    access: str
    protocol: str
    ports: list | None
    sources: list | None
    targets: list | None

    def matches(self, flow: Flow, reaches) -> bool | None:
        """None means the plan does not say enough to tell."""
        if self.direction != flow.direction.lower() or self.protocol not in ("*", "tcp"):
            return False
        answers = [
            _port_in(flow.port, self.ports),
            _address_in(flow.source, self.sources, reaches),
            _address_in(flow.target, self.targets, reaches),
        ]
        if False in answers:
            return False
        return None if None in answers else True


DEFAULTS = [
    Rule("AllowVnetInBound", 65000, "inbound", "Allow", "*", [(0, 65535)], [VNET], [VNET]),
    Rule("DenyAllInBound", 65500, "inbound", "Deny", "*", [(0, 65535)], [ANY], [ANY]),
    Rule("AllowVnetOutBound", 65000, "outbound", "Allow", "*", [(0, 65535)], [VNET], [VNET]),
    Rule("AllowInternetOutBound", 65001, "outbound", "Allow", "*", [(0, 65535)], [ANY], [INTERNET]),
    Rule("DenyAllOutBound", 65500, "outbound", "Deny", "*", [(0, 65535)], [ANY], [ANY]),
]


@dataclass
class Group:
    name: str
    resource_group: str | None = None
    inline: bool = False
    rules: list[Rule] = field(default_factory=list)

    @cached_property
    def ordered(self):
        return sorted([*self.rules, *DEFAULTS], key=lambda r: r.priority)

    def decide(self, flow: Flow, reaches) -> tuple[str, str, int]:
        """(Allow, Deny or Unknown, name of the rule that decides, its priority)."""
        unreadable = []
        for rule in self.ordered:
            match = rule.matches(flow, reaches)
            if match is None:
                unreadable.append(rule)
            elif match:
                doubt = next((r for r in unreadable if r.access != rule.access), None)
                if doubt:
                    return "Unknown", doubt.name, doubt.priority
                return rule.access, rule.name, rule.priority
        raise AssertionError("the default rules match everything")


def _port_in(port, ranges):
    return None if ranges is None else any(low <= port <= high for low, high in ranges)


def _address_in(address, prefixes, reaches):
    if prefixes is None:
        return None
    known = any(address in net for net in reaches)
    doubt = False
    for prefix in prefixes:
        if prefix == ANY or (prefix == VNET and known) or (prefix == INTERNET and not known and not is_private(address)):
            return True
        if isinstance(prefix, str) and prefix not in (VNET, INTERNET):
            doubt = True
        elif not isinstance(prefix, str) and address in prefix:
            return True
    return None if doubt else False


# ipaddress calls documentation ranges private as well, which would hide them from the Internet tag.
PRIVATE = [ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "100.64.0.0/10", "fc00::/7")]


def is_private(address) -> bool:
    return any(address in net for net in PRIVATE)


def _both(values, name):
    found = [v for v in [values.get(name), *(values.get(name + ("es" if name.endswith("x") else "s")) or [])] if v]
    return found or None


def _ports(values):
    found = _both(values, "destination_port_range")
    if found is None:
        return None
    out = []
    for text in found:
        if text == "*":
            out.append((0, 65535))
            continue
        low, _, high = str(text).partition("-")
        if not low.isdigit() or (high and not high.isdigit()):
            return None
        out.append((int(low), int(high or low)))
    return out


def _prefixes(values, side):
    found = _both(values, f"{side}_address_prefix")
    if found is None or values.get(f"{side}_application_security_group_ids"):
        return None
    out = []
    for text in found:
        lowered = str(text).lower()
        if lowered in ("*", "any", "0.0.0.0/0"):
            out.append(ANY)
            continue
        try:
            out.append(ip_network(lowered, strict=False))
        except ValueError:
            out.append(lowered)
    return out


def _rule(values) -> Rule:
    priority = values.get("priority")
    return Rule(
        name=str(values.get("name") or "unnamed rule"),
        priority=priority if isinstance(priority, int) else 0,
        direction=str(values.get("direction")).lower(),
        access="Allow" if str(values.get("access")).lower() == "allow" else "Deny",
        protocol=str(values.get("protocol") or "*").lower(),
        ports=_ports(values),
        sources=_prefixes(values, "source"),
        targets=_prefixes(values, "destination"),
    )


def read_groups(changes) -> dict[str, Group]:
    """Every security group named in the plan, with the rules it will have afterwards."""
    groups: dict[str, Group] = {}
    after = [(c.get("type"), (c.get("change") or {}).get("after")) for c in changes]
    for kind, values in after:
        if kind == "azurerm_network_security_rule" and values:
            name = values.get("network_security_group_name") or "unnamed group"
            group = groups.setdefault(name, Group(name, values.get("resource_group_name")))
            group.rules.append(_rule(values))
    for kind, values in after:
        if kind == "azurerm_network_security_group" and values:
            name = values.get("name") or "unnamed group"
            group = groups.setdefault(name, Group(name))
            group.resource_group = values.get("resource_group_name") or group.resource_group
            inline = values.get("security_rule") or []
            # An imported group also lists its separate rules here; Terraform refuses a mix of both styles.
            group.inline = bool(inline) and not group.rules
            have = {r.name for r in group.rules}
            group.rules += [r for r in map(_rule, inline) if r.name not in have]
    return groups
