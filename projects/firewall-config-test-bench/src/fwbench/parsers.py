"""Readers for a documented subset of four vendor syntaxes, all producing the same rule model.

A condition the reader cannot evaluate is kept on the rule as `unknown`; it is never dropped.
"""

import re
import shlex
from ipaddress import IPv4Network

from .model import ANY, ANY_SERVICE, Policy, Rule

PORT_NAMES = {"https": 443, "www": 80, "http": 80, "ssh": 22, "domain": 53, "smtp": 25}
PREDEFINED = {
    "junos-https": [("tcp", 443, 443)],
    "junos-http": [("tcp", 80, 80)],
    "junos-ssh": [("tcp", 22, 22)],
    "service-https": [("tcp", 443, 443)],
    "service-http": [("tcp", 80, 80)],
    "https": [("tcp", 443, 443)],
    "http": [("tcp", 80, 80)],
    "ssh": [("tcp", 22, 22)],
}


def net(text: str) -> IPv4Network:
    return IPv4Network(text, strict=False)


def port(text: str) -> int:
    value = PORT_NAMES.get(text.lower())
    if value is None:
        value = int(text)
    if not 0 <= value <= 65535:
        raise ValueError(f"port {text} is out of range")
    return value


class Book:
    """Named addresses and services; groups may name other groups."""

    def __init__(self) -> None:
        self.nets: dict[str, list] = {}
        self.services: dict[str, list] = {}

    @staticmethod
    def expand(table: dict, name: str, seen: frozenset = frozenset()) -> list | None:
        if name in seen or name not in table:
            return None
        out = []
        for item in table[name]:
            if isinstance(item, str):
                inner = Book.expand(table, item, seen | {name})
                if inner is None:
                    return None
                out += inner
            else:
                out.append(item)
        return out

    def addresses(self, rule: Rule, names: list[str], side: str) -> list:
        out = []
        for name in names:
            if name.lower() == "any":
                return [ANY]
            found = self.expand(self.nets, name)
            if not found:
                rule.unknown.append(f"{side} object '{name}' is not defined in this config")
                return [ANY]
            out += found
        return out

    def service_list(self, rule: Rule, names: list[str]) -> list:
        out = []
        for name in names:
            if name.lower() == "any":
                return [ANY_SERVICE]
            found = self.expand(self.services, name) or PREDEFINED.get(name.lower())
            if not found:
                rule.unknown.append(f"service '{name}' is not defined in this config")
                return [ANY_SERVICE]
            out += found
        return out


def unreadable(policy: Policy, number: int, text: str, why: str, action: str = "permit") -> None:
    """A rule line that cannot be read still counts: it might match anything."""
    policy.skip(number, text, why)
    policy.rules.append(
        Rule(f"line {number}", action, number, [ANY], [ANY], [ANY_SERVICE], unknown=[f"line not understood: {why}"])
    )


def lines(config: str):
    for number, raw in enumerate(config.splitlines(), 1):
        text = raw.strip()
        if text and not text.startswith(("!", "#", ":")):
            yield number, text


def parse_cisco_asa(config: str) -> Policy:
    policy, book = Policy(), Book()
    group = None
    access = []
    for number, text in lines(config):
        words = text.split()
        try:
            if m := re.fullmatch(r"object(?:-group)? network (\S+)", text):
                group = ("net", m[1])
                book.nets[m[1]] = []
            elif m := re.fullmatch(r"object-group service (\S+) (tcp|udp)", text):
                group = ("svc", m[1], m[2])
                book.services[m[1]] = []
            elif group and group[0] == "net" and words[0] in ("host", "subnet", "network-object", "group-object"):
                rest = words[1:] if words[0] in ("network-object", "group-object") else words
                if words[0] == "group-object" or rest[0] == "object":
                    book.nets[group[1]].append(rest[-1])
                elif rest[0] == "host":
                    book.nets[group[1]].append(net(rest[1]))
                elif rest[0] == "subnet":
                    book.nets[group[1]].append(net(f"{rest[1]}/{rest[2]}"))
                else:
                    book.nets[group[1]].append(net(f"{rest[0]}/{rest[1]}"))
            elif group and group[0] == "svc" and words[0] == "port-object":
                low = port(words[2])
                high = port(words[3]) if words[1] == "range" else low
                book.services[group[1]].append((group[2], low, high))
            elif words[0] == "access-list":
                group = None
                if words[2:3] != ["remark"]:
                    access.append((number, text, words))
            else:
                group = None
                policy.skip(number, text, "not part of the access policy")
        except (ValueError, IndexError) as error:
            policy.skip(number, text, f"could not read it ({error})")
    for number, text, words in access:
        action = "deny" if "deny" in words[:4] else "permit"
        try:
            asa_rule(policy, book, number, words)
        except (ValueError, IndexError) as error:
            unreadable(policy, number, text, str(error) or "unexpected syntax", action)
    return policy


def asa_rule(policy: Policy, book: Book, number: int, words: list[str]) -> None:
    _, acl, kind, action, proto, *rest = words
    if kind != "extended" or action not in ("permit", "deny") or proto not in ("tcp", "udp", "icmp", "ip"):
        raise ValueError(f"unsupported form '{kind} {action} {proto}'")
    rule = Rule(f"{acl} #{sum(1 for r in policy.rules) + 1}", action, number)

    def address(side: str) -> list:
        head = rest.pop(0)
        if head in ("any", "any4"):
            return [ANY]
        if head == "host":
            return [net(rest.pop(0))]
        if head in ("object", "object-group"):
            return book.addresses(rule, [rest.pop(0)], side)
        return [net(f"{head}/{rest.pop(0)}")]

    rule.src = address("source")
    rule.dst = address("destination")
    services = [(proto, 0, 65535)]
    while rest:
        word = rest.pop(0)
        if word == "eq":
            value = port(rest.pop(0))
            services = [(proto, value, value)]
        elif word == "range":
            services = [(proto, port(rest.pop(0)), port(rest.pop(0)))]
        elif word == "object-group":
            name = rest.pop(0)
            services = book.expand(book.services, name)
            if not services:
                rule.unknown.append(f"port group '{name}' is not defined in this config")
                services = [(proto, 0, 65535)]
        elif word == "inactive":
            rule.enabled = False
        elif word == "time-range":
            rule.unknown.append(f"applies only during time range '{rest.pop(0)}'")
        elif word == "log":
            rest.clear()
        else:
            raise ValueError(f"unsupported keyword '{word}'")
    rule.services = services
    policy.rules.append(rule)


def values(words: list[str]) -> list[str]:
    return [w for w in words if w not in ("[", "]")]


def parse_juniper_srx(config: str) -> Policy:
    policy, book = Policy(), Book()
    rules: dict[str, dict] = {}
    apps: dict[str, dict] = {}
    for number, text in lines(config):
        words = text.split()
        try:
            if words[:4] == ["set", "security", "address-book", "global"]:
                if words[4] == "address":
                    book.nets[words[5]] = [net(words[6])]
                elif words[4] == "address-set":
                    book.nets.setdefault(words[5], []).append(words[7])
                else:
                    raise ValueError("unsupported address-book entry")
            elif words[:3] == ["set", "applications", "application"]:
                apps.setdefault(words[3], {})[words[4]] = words[5]
            elif words[1:3] == ["security", "policies"] and words[0] in ("set", "deactivate"):
                name = words[words.index("policy") + 1]
                tail = words[words.index("policy") + 2 :]
                item = rules.setdefault(name, {"line": number, "src": [], "dst": [], "app": [], "action": None, "rest": []})
                if words[0] == "deactivate":
                    item["off"] = True
                elif tail[:2] == ["match", "source-address"]:
                    item["src"] += values(tail[2:])
                elif tail[:2] == ["match", "destination-address"]:
                    item["dst"] += values(tail[2:])
                elif tail[:2] == ["match", "application"]:
                    item["app"] += values(tail[2:])
                elif tail[:1] == ["then"] and tail[1] in ("permit", "deny", "reject"):
                    item["action"] = "permit" if tail[1] == "permit" else "deny"
                    item["line"] = number
                    if "idp-policy" in tail or "idp" in tail:
                        item["rest"].append(("note", "intrusion prevention inspects this traffic after the permit"))
                elif tail[:2] == ["then", "log"]:
                    pass
                else:
                    item["rest"].append(("unknown", f"condition '{' '.join(tail)}' is not evaluated"))
                    policy.skip(number, text, "condition is not evaluated")
            else:
                policy.skip(number, text, "not part of the access policy")
        except (ValueError, IndexError) as error:
            policy.skip(number, text, f"could not read it ({error})")
    for name, app in apps.items():
        try:
            low, _, high = app["destination-port"].partition("-")
            book.services[name] = [(app["protocol"], port(low), port(high or low))]
        except (KeyError, ValueError):
            policy.skip(0, f"application {name}", "needs a protocol and a destination port")
    for name, item in rules.items():
        rule = Rule(name, item["action"] or "deny", item["line"], enabled=not item.get("off"))
        rule.src = book.addresses(rule, item["src"] or ["any"], "source")
        rule.dst = book.addresses(rule, item["dst"] or ["any"], "destination")
        rule.services = book.service_list(rule, item["app"] or ["any"])
        if not item["action"]:
            rule.unknown.append("policy has no permit or deny action")
        for kind, message in item["rest"]:
            (rule.notes if kind == "note" else rule.unknown).append(message)
        policy.rules.append(rule)
    return policy


def parse_palo_alto(config: str) -> Policy:
    policy, book = Policy(), Book()
    rules: dict[str, dict] = {}
    for number, text in lines(config):
        try:
            words = shlex.split(text)
            if words[:2] == ["set", "address"] and words[3] == "ip-netmask":
                book.nets[words[2]] = [net(words[4])]
            elif words[:2] == ["set", "address-group"] and words[3] == "static":
                book.nets[words[2]] = values(words[4:])
            elif words[:2] == ["set", "service"] and words[3] == "protocol":
                parts = [p.partition("-") for p in words[6].split(",")]
                book.services[words[2]] = [(words[4], port(a), port(b or a)) for a, _, b in parts]
            elif words[:4] == ["set", "rulebase", "security", "rules"]:
                name, key, given = words[4], words[5], values(words[6:])
                item = rules.setdefault(name, {"line": number})
                item[key] = given
                if key == "action":
                    item["line"] = number
            else:
                policy.skip(number, text, "not part of the access policy")
        except (ValueError, IndexError) as error:
            policy.skip(number, text, f"could not read it ({error})")
    for name, item in rules.items():
        action = item.get("action", [""])[0]
        rule = Rule(name, "permit" if action == "allow" else "deny", item["line"])
        rule.src = book.addresses(rule, item.get("source", ["any"]), "source")
        rule.dst = book.addresses(rule, item.get("destination", ["any"]), "destination")
        rule.services = book.service_list(rule, item.get("service", ["any"]))
        rule.enabled = item.get("disabled", ["no"]) != ["yes"]
        if action not in ("allow", "deny", "drop"):
            rule.unknown.append("rule has no allow or deny action")
        for key in ("application", "source-user", "category"):
            if item.get(key, ["any"]) != ["any"]:
                rule.unknown.append(f"{key} '{' '.join(item[key])}' is not evaluated")
        policy.rules.append(rule)
    return policy


def parse_check_point(config: str) -> Policy:
    policy, book = Policy(), Book()
    access = []
    for number, text in lines(config):
        try:
            words = shlex.split(text)
            if words[:2] != ["mgmt_cli", "add"]:
                policy.skip(number, text, "not part of the access policy")
                continue
            kind = words[2]
            pairs = dict(zip(words[3::2], words[4::2]))
            if kind == "host":
                book.nets[pairs["name"]] = [net(pairs["ip-address"])]
            elif kind == "network":
                book.nets[pairs["name"]] = [net(f"{pairs['subnet']}/{pairs['mask-length']}")]
            elif kind == "group":
                book.nets[pairs["name"]] = [v for k, v in pairs.items() if k.startswith("members")]
            elif kind in ("service-tcp", "service-udp"):
                low, _, high = pairs["port"].partition("-")
                book.services[pairs["name"]] = [(kind[-3:], port(low), port(high or low))]
            elif kind == "access-rule":
                access.append((number, text, pairs))
            else:
                policy.skip(number, text, f"object type '{kind}' is not supported")
        except (ValueError, IndexError, KeyError) as error:
            policy.skip(number, text, f"could not read it ({error})")
    known = ("layer", "position", "name", "source", "destination", "service", "action", "enabled", "track")
    for number, text, pairs in access:
        rule = Rule(pairs.get("name", f"line {number}"), "permit" if pairs.get("action") == "Accept" else "deny", number)

        def many(key: str, given: dict = pairs) -> list[str]:
            return [v for k, v in given.items() if k.split(".")[0] == key] or ["any"]

        rule.src = book.addresses(rule, many("source"), "source")
        rule.dst = book.addresses(rule, many("destination"), "destination")
        rule.services = book.service_list(rule, many("service"))
        rule.enabled = pairs.get("enabled", "true") != "false"
        if pairs.get("action") not in ("Accept", "Drop", "Reject"):
            rule.unknown.append("rule action is not Accept, Drop or Reject")
        for key, value in pairs.items():
            base = key.split(".")[0]
            if base == "time":
                rule.unknown.append(f"applies only during time object '{value}'")
            elif base not in known:
                rule.unknown.append(f"field '{key}' is not evaluated")
        policy.rules.append(rule)
    return policy


PARSERS = {
    "cisco-asa": parse_cisco_asa,
    "juniper-srx": parse_juniper_srx,
    "palo-alto": parse_palo_alto,
    "check-point": parse_check_point,
}
