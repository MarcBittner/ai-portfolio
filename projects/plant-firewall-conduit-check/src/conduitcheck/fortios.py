"""A strict reader and writer for the part of the FortiOS CLI that decides which packets pass.

Anything the checker cannot model is an error, never skipped: an ignored `negate` or user group
would turn a wrong verdict into a confident one.
"""

import ipaddress
import re
import shlex
from dataclasses import dataclass, field, replace

PROTO = {"tcp": 0, "udp": 1, "icmp": 2}
# A service is a set of numbers: protocol * 65536 + port, or ICMP type in place of the port.
ALL_ICMP = ((2 * 65536, 2 * 65536 + 255),)
PING = 2 * 65536 + 8
ALL_SERVICES = ((0, 2 * 65536 + 255),)
ALL_ADDRESSES = ((0, 2**32 - 1),)
INTERFACES = ("corp", "vpn-cloud", "idmz", "ot-ops", "ot-cell")

BUILTIN_SERVICES = {
    "ALL": ALL_SERVICES,
    "HTTPS": ((443, 443),),
    "RDP": ((3389, 3389),),
    "SSH": ((22, 22),),
    "DNS": ((53, 53), (65536 + 53, 65536 + 53)),
    "PING": ((PING, PING),),
}

TABLES = {
    "firewall address": "addresses",
    "firewall addrgrp": "addrgrps",
    "firewall service custom": "services",
    "firewall service group": "servgrps",
    "firewall policy": "policies",
}
LIST_KEYS = ("srcintf", "dstintf", "srcaddr", "dstaddr", "service")
# Settings that cannot change which packets match here.
IGNORED = {"comments", "logtraffic", "uuid", "nat", "color", "comment"}


class ChangeError(ValueError):
    pass


@dataclass(frozen=True)
class Policy:
    id: int
    name: str = ""
    srcintf: tuple = ()
    dstintf: tuple = ()
    srcaddr: tuple = ()
    dstaddr: tuple = ()
    service: tuple = ()
    action: str = "deny"
    status: str = "enable"


@dataclass(frozen=True)
class Config:
    addresses: dict = field(default_factory=dict)
    addrgrps: dict = field(default_factory=dict)
    services: dict = field(default_factory=dict)
    servgrps: dict = field(default_factory=dict)
    policies: tuple = ()

    def resolve_address(self, name, memo=None):
        return _resolve(name, self.addresses, self.addrgrps, {"all": ALL_ADDRESSES}, "address", {} if memo is None else memo)

    def resolve_service(self, name, memo=None):
        return _resolve(name, self.services, self.servgrps, BUILTIN_SERVICES, "service", {} if memo is None else memo)


def _resolve(name, objects, groups, builtins, kind, memo):
    if name in builtins:
        return list(builtins[name])
    if name in objects:
        return list(objects[name])
    if name not in groups:
        raise ChangeError(f"unknown {kind} '{_short(name)}'")
    # `memo` holds each group once, so shared members cost nothing and None marks a group still open.
    if name in memo:
        if memo[name] is None:
            raise ChangeError(f"{kind} group '{name}' contains itself")
        return memo[name]
    if len(memo) > 80:
        raise ChangeError("too many objects for this demo firewall")
    memo[name] = None
    found = set()
    for member in groups[name]:
        found.update(_resolve(member, objects, groups, builtins, kind, memo))
    memo[name] = sorted(found)
    return memo[name]


def _policy_number(text):
    return int(text) if re.fullmatch(r"[0-9]{1,6}", text) else None


def _short(text):
    return text if len(text) <= 60 else text[:60] + "..."


def apply_change(base: Config, text: str) -> Config:
    """Return the config that would result from pasting `text` into the firewall. `base` is not touched."""
    try:
        text.encode()
    except UnicodeEncodeError:
        raise ChangeError("the text has characters that cannot be read") from None
    tables = {attr: dict(getattr(base, attr)) for attr in TABLES.values() if attr != "policies"}
    policies = {p.id: p for p in base.policies}
    order = [p.id for p in base.policies]
    table = entry = None
    settings: dict = {}
    number = 0

    def fail(message):
        raise ChangeError(f"line {number}: {message}")

    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        try:
            words = shlex.split(line)
        except ValueError:
            fail("unbalanced quote")
        verb, args = words[0], words[1:]
        if table is None:
            name = " ".join(args)
            if verb != "config" or name not in TABLES:
                fail(f"'{_short(line)}' is not supported. Start with config firewall policy, address, addrgrp, "
                     "service custom or service group")
            table = TABLES[name]
        elif entry is None:
            if verb == "end" and not args:
                table = None
            elif verb == "edit" and len(args) == 1:
                entry, settings = args[0], {}
                if table == "policies":
                    number_given = _policy_number(entry)
                    if number_given is None:
                        fail("a policy is edited by its number")
                    entry = number_given or max(order, default=0) + 1
                elif entry == "all" or entry in BUILTIN_SERVICES:
                    fail(f"'{entry}' is built in and cannot be edited")
            elif verb == "delete" and len(args) == 1:
                if table == "policies":
                    key = _policy_number(args[0])
                    if key not in policies:
                        fail(f"there is no policy {_short(args[0])}")
                    del policies[key]
                    order.remove(key)
                elif tables[table].pop(args[0], None) is None:
                    fail(f"there is no object '{_short(args[0])}'")
            elif verb == "move" and table == "policies" and len(args) == 3 and args[1] in ("before", "after"):
                ids = [_policy_number(a) for a in (args[0], args[2])]
                for given, key in zip((args[0], args[2]), ids):
                    if key not in policies:
                        fail(f"there is no policy {_short(given)}")
                if ids[0] != ids[1]:
                    order.remove(ids[0])
                    order.insert(order.index(ids[1]) + (args[1] == "after"), ids[0])
            else:
                fail(f"'{_short(line)}' is not supported here")
        elif verb == "set" and len(args) >= 2:
            settings[args[0]] = args[1:]
        elif verb == "unset" and len(args) == 1:
            settings[args[0]] = []
        elif verb == "next" and not args:
            try:
                if table == "policies":
                    if entry not in policies:
                        order.append(entry)
                    policies[entry] = _policy(policies.get(entry), entry, settings)
                else:
                    tables[table][entry] = _object(table, entry, settings, tables[table].get(entry))
            except ChangeError as error:
                fail(str(error))
            entry = None
        else:
            fail(f"'{_short(line)}' is not supported here")
    if table is not None:
        raise ChangeError(f"line {number}: a config block is never closed with 'end'")
    result = Config(policies=tuple(policies[i] for i in order), **tables)
    _validate(result)
    return result


def _policy(old, key, settings):
    values = {}
    for name, args in settings.items():
        if name in LIST_KEYS:
            values[name] = tuple(args)
        elif name == "name":
            values[name] = " ".join(args)
        elif (name, *args) in (("action", "accept"), ("action", "deny"), ("status", "enable"), ("status", "disable")):
            values[name] = args[0]
        elif name == "schedule" and args == ["always"]:
            continue
        elif name not in IGNORED:
            raise ChangeError(f"'{_short(' '.join((name, *args)))}' is a setting this check does not model, so it stops here")
    policy = replace(old or Policy(id=key), **values)
    missing = [k for k in LIST_KEYS if not getattr(policy, k)]
    if missing:
        raise ChangeError(f"policy {key} is missing {', '.join(missing)}")
    for interface in (*policy.srcintf, *policy.dstintf):
        if interface != "any" and interface not in INTERFACES:
            raise ChangeError(f"unknown interface '{_short(interface)}'")
    return policy


def _object(table, name, settings, old):
    settings = {k: v for k, v in settings.items() if k not in IGNORED}
    if old and not settings:
        return old
    if table in ("addrgrps", "servgrps"):
        if set(settings) != {"member"}:
            raise ChangeError(f"group '{_short(name)}' takes only 'set member'")
        if not settings["member"]:
            raise ChangeError(f"group '{_short(name)}' has no member")
        return tuple(settings["member"])
    try:
        return _address(settings) if table == "addresses" else _service(settings, old or ())
    except (ValueError, KeyError, IndexError):
        raise ChangeError(f"'{_short(name)}' has settings this check cannot read") from None


def _address(settings):
    kind = settings.pop("type", ["ipmask"])[0]
    if kind == "iprange" and set(settings) == {"start-ip", "end-ip"}:
        low, high = (int(ipaddress.IPv4Address(settings[k][0])) for k in ("start-ip", "end-ip"))
        if low > high:
            raise ValueError
    elif kind == "ipmask" and set(settings) == {"subnet"}:
        network = ipaddress.IPv4Network("/".join(settings["subnet"]), strict=False)
        low, high = int(network[0]), int(network[-1])
    else:
        raise ValueError
    return ((low, high),)


def _service(settings, old):
    protocol = settings.pop("protocol", ["ICMP" if old == ALL_ICMP else "TCP/UDP/SCTP"])[0]
    if protocol == "ICMP" and not any(settings.values()):
        return ALL_ICMP
    if protocol != "TCP/UDP/SCTP" or not settings or set(settings) - {"tcp-portrange", "udp-portrange"}:
        raise ValueError
    # An edit touches only the protocols it names; the firewall keeps the rest of the service.
    ranges = [r for r in old if r[0] < 2 * 65536 and f"{('tcp', 'udp')[r[0] // 65536]}-portrange" not in settings]
    for key, items in settings.items():
        offset = PROTO[key.split("-")[0]] * 65536
        for item in items:
            low, _, high = item.partition("-")
            low, high = int(low), int(high or low)
            if not 0 < low <= high < 65536:
                raise ValueError
            ranges.append((offset + low, offset + high))
    if not ranges:
        raise ValueError
    return tuple(sorted(ranges))


def _validate(config):
    if len(config.policies) > 40 or len(config.addresses) + len(config.addrgrps) > 80:
        raise ChangeError("too many objects for this demo firewall")
    if len(config.services) + len(config.servgrps) > 80:
        raise ChangeError("too many objects for this demo firewall")
    # The page keeps applied configs in memory, so their size has a limit too.
    if len(repr(config)) > 40_000:
        raise ChangeError("too many objects for this demo firewall")
    addresses, services = {}, {}
    for name in config.addrgrps:
        config.resolve_address(name, addresses)
    for name in config.servgrps:
        config.resolve_service(name, services)
    names = {}
    for policy in config.policies:
        if policy.name and names.setdefault(policy.name, policy.id) != policy.id:
            raise ChangeError(f"the name '{_short(policy.name)}' is already used by policy {names[policy.name]}")
        for name in (*policy.srcaddr, *policy.dstaddr):
            config.resolve_address(name)
        for name in policy.service:
            config.resolve_service(name)


def _quoted(values):
    return " ".join('"' + v.replace("\\", "\\\\").replace('"', '\\"') + '"' for v in values)


def _object_lines(attr, value, old=()):
    if attr in ("addrgrps", "servgrps"):
        return [f"set member {_quoted(value)}"]
    if attr == "addresses":
        low, high = (ipaddress.IPv4Address(v) for v in value[0])
        networks = list(ipaddress.summarize_address_range(low, high))
        if len(networks) == 1:
            return ["set type ipmask", f"set subnet {networks[0].network_address} {networks[0].netmask}"]
        return ["set type iprange", f"set start-ip {low}", f"set end-ip {high}"]
    if value == ALL_ICMP:
        return ["set protocol ICMP"]
    lines = ["set protocol TCP/UDP/SCTP"]
    for proto in ("tcp", "udp"):
        ports = [(lo % 65536, hi % 65536) for lo, hi in value if lo // 65536 == PROTO[proto]]
        if ports:
            text = " ".join(str(lo) if lo == hi else f"{lo}-{hi}" for lo, hi in ports)
            lines.append(f"set {proto}-portrange {text}")
        elif any(lo // 65536 == PROTO[proto] for lo, _ in old or ()):
            lines.append(f"unset {proto}-portrange")
    return lines


def _policy_lines(policy, old):
    lines = [f"set name {_quoted([policy.name])}"] if policy.name else ["unset name"] if old and old.name else []
    lines += [f"set {key} {_quoted(getattr(policy, key))}" for key in LIST_KEYS]
    return lines + [f"set action {policy.action}", f"set status {policy.status}"]


def block(table, body):
    return [f"config {table}", *("    " + line for line in body), "end"] if body else []


def edit(key, lines):
    name = key if isinstance(key, int) else _quoted([key])
    return [f"edit {name}", *("    " + line for line in lines), "next"]


def diff_script(current: Config, target: Config) -> str:
    """CLI that turns `current` into `target`. Objects come first and leave last, so nothing dangles."""
    out, removals = [], []
    for table, attr in TABLES.items():
        if attr == "policies":
            continue
        have, want = getattr(current, attr), getattr(target, attr)
        body = [line for k, v in want.items() if have.get(k) != v for line in edit(k, _object_lines(attr, v, have.get(k)))]
        out += block(table, body)
        removals = block(table, [f"delete {_quoted([k])}" for k in have if k not in want]) + removals

    have = {p.id: p for p in current.policies}
    wanted = [p.id for p in target.policies]
    body = [f"delete {i}" for i in have if i not in wanted]
    order = [i for i in have if i in wanted]
    for policy in target.policies:
        if have.get(policy.id) != policy:
            body += edit(policy.id, _policy_lines(policy, have.get(policy.id)))
            if policy.id not in have:
                order.append(policy.id)
    for index, key in enumerate(wanted):
        if order[index] != key:
            body.append(f"move {key} before {order[index]}")
            order.remove(key)
            order.insert(index, key)
    out += block("firewall policy", body) + removals
    return "\n".join(out) + "\n" if out else ""
