"""AWS security groups and Azure network security groups, from the JSON their command lines print."""
import json
from dataclasses import dataclass, field

from .net import ADDED, ALL_PORTS, ANY, MAX_ADDRESSES, MAX_RULES, WAVE, InputError, Packet, Rule, cidr, first_match, ip, show, show_range


@dataclass
class Cloud:
    name: str
    kind: str
    nets: tuple
    attachment: int
    gateway: int
    hosts: dict = field(default_factory=dict)  # AWS: address -> (name, group ids)
    groups: dict = field(default_factory=dict)  # group -> rules
    subnets: list = field(default_factory=list)  # Azure: (range, group)
    skipped: list = field(default_factory=list)

    def group_of(self, dst: int) -> str:
        if self.kind == "AWS security group":
            return self.hosts[dst][1][0] if dst in self.hosts else ""
        return next((g for net, g in self.subnets if net[0] <= dst <= net[1]), "")

    def rules_for(self, dst: int) -> list[Rule]:
        if self.kind == "AWS security group":
            return [r for g in self.hosts.get(dst, ("", []))[1] for r in self.groups[g]]
        return self.groups.get(self.group_of(dst), [])

    def decide(self, p: Packet, day: str, wave: int) -> tuple[bool, Rule | None, str]:
        if self.kind == "AWS security group":
            if p.dst not in self.hosts:
                return False, None, f"no instance in {self.name} has the address {show(p.dst)}"
            rule = first_match(self.rules_for(p.dst), p, day, wave)
            return bool(rule), rule, "" if rule else f"no rule in {', '.join(self.hosts[p.dst][1])} allows it"
        if not self.group_of(p.dst):
            return True, None, "no security group on this subnet, so everything is allowed"
        rule = first_match(self.rules_for(p.dst), p, day, wave)
        return (rule.permit, rule, "") if rule else (False, None, "no rule matched")


def number(tag, text: str) -> int:
    found = tag.search(text or "")
    return int(found[1]) if found else 0


def limit(rules: int, addresses: int, file: str) -> None:
    if rules > MAX_RULES or addresses > MAX_ADDRESSES:
        raise InputError(f"{file}: at most {MAX_RULES} rules and {MAX_ADDRESSES} addresses in one file in this demo")


def read(text: str, file: str) -> Cloud:
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise InputError(f"{file} line {e.lineno}: not JSON: {e.msg}") from None
    except RecursionError:
        raise InputError(f"{file}: nested too deep") from None
    try:
        if "SecurityGroups" in data:
            return aws(data, file)
        if "networkSecurityGroups" in data:
            return azure(data, file)
    except KeyError as e:
        raise InputError(f"{file}: the field {e} is missing") from None
    except (TypeError, AttributeError, ValueError, OverflowError) as e:
        raise InputError(f"{file}: {e}") from None
    raise InputError(f"{file}: expected SecurityGroups (AWS) or networkSecurityGroups (Azure)")


def aws(data: dict, file: str) -> Cloud:
    vpc = data["Vpc"]
    c = Cloud(file, "AWS security group", (cidr(vpc["CidrBlock"]),), ip(vpc["Attachment"]), ip(vpc["Gateway"]))
    for i in data["Instances"]:
        c.hosts[ip(i["PrivateIpAddress"])] = (i["Name"], list(i["SecurityGroups"]))
    total = 0
    for g in data["SecurityGroups"]:
        rules = c.groups[g["GroupId"]] = []
        for n, p in enumerate(g["IpPermissions"], 1):
            proto = {"-1": "ip"}.get(str(p["IpProtocol"]), str(p["IpProtocol"]))
            ports = ALL_PORTS if proto == "ip" else ((int(p["FromPort"]), int(p["ToPort"])),)
            sources = [(cidr(r["CidrIp"]), r.get("Description", "")) for r in p.get("IpRanges", [])]
            for pair in p.get("UserIdGroupPairs", []):
                sources += [((a, a), pair.get("Description", "")) for a, (_, held) in c.hosts.items() if pair["GroupId"] in held]
                limit(total + len(sources), 0, file)
            total += len(sources)
            limit(total, 0, file)
            for src, about in sources:
                span = "all ports" if proto == "ip" else f"{proto} {ports[0][0]}" + (f"-{ports[0][1]}" if ports[0][0] != ports[0][1] else "")
                rules.append(Rule(True, proto, (src,), ANY, ports, wave=number(WAVE, about), added=number(ADDED, about), line=n,
                                  text=f"{g['GroupId']}: allow {span} from {show_range(src)}", owner=g["GroupId"]))
        if any(e.get("IpProtocol") != "-1" for e in g.get("IpPermissionsEgress", [])):
            c.skipped.append(f"{file}: outbound rules of {g['GroupId']}")
    for name, held in c.hosts.values():
        for g in held:
            if g not in c.groups:
                raise InputError(f"{file}: {name} uses {g}, which is not in SecurityGroups")
        if not held:
            raise InputError(f"{file}: {name} has no security group")
    return c


def several(rule: dict, one: str, many: str) -> list:
    return list(rule.get(many) or []) or [rule[one]]


def azure(data: dict, file: str) -> Cloud:
    v = data["virtualNetwork"]
    nets = tuple(cidr(x) for x in v["addressPrefixes"])
    # Azure's VirtualNetwork tag also covers every network that is connected to the VNet, on-premises ones included.
    tag = nets + tuple(cidr(x) for x in v.get("connectedPrefixes", []))
    c = Cloud(file, "Azure security group", nets, ip(v["attachment"]), ip(v["gateway"]))

    def places(words) -> tuple:
        out: list = []
        for w in words:
            out += ANY if w in ("*", "0.0.0.0/0") else tag if w == "VirtualNetwork" else [cidr(w if "/" in str(w) else f"{w}/32")]
        return tuple(out)

    total = size = 0
    for g in data["networkSecurityGroups"]:
        rules, seen = [], {}
        for r in g["securityRules"]:
            if r.get("direction", "Inbound") != "Inbound":
                c.skipped.append(f"{file}: outbound rule {r['name']}")
                continue
            order = int(r["priority"])
            if order in seen:
                raise InputError(f"{file}: {r['name']} and {seen[order]} both have priority {order}")
            if not 100 <= order <= 4096:
                raise InputError(f"{file}: {r['name']} has priority {order}; Azure takes 100 to 4096")
            seen[order] = r["name"]
            if r["access"] not in ("Allow", "Deny"):
                raise InputError(f"{file}: {r['name']} has access {r['access']!r}; use Allow or Deny")
            ports = []
            for span in several(r, "destinationPortRange", "destinationPortRanges"):
                lo, _, hi = "0-65535".partition("-") if str(span) == "*" else str(span).partition("-")
                ports.append((int(lo), int(hi or lo)))
            proto = {"*": "ip"}.get(r["protocol"], r["protocol"].lower())
            about = r.get("description", "")
            # With protocol * Azure still honours the ports, so tcp and udp become two rules.
            for one in ("tcp", "udp") if proto == "ip" and tuple(ports) != ALL_PORTS else (proto,):
                total += 1
                limit(total, size, file)
                rules.append(Rule(
                    r["access"] == "Allow", one, places(several(r, "sourceAddressPrefix", "sourceAddressPrefixes")),
                    places(several(r, "destinationAddressPrefix", "destinationAddressPrefixes")), tuple(ports),
                    wave=number(WAVE, about), added=number(ADDED, about), line=order, owner=g["name"],
                    text=f"{g['name']}: priority {order} {r['name']}, {r['access'].lower()}"))
                size += len(rules[-1].src) + len(rules[-1].dst) + len(ports)
        rules.append(Rule(True, "ip", tag, tag, line=65000, owner=g["name"],
                          text=f"{g['name']}: priority 65000 AllowVnetInBound, Azure's own default"))
        rules.append(Rule(False, "ip", ANY, ANY, line=65500, owner=g["name"],
                          text=f"{g['name']}: priority 65500 DenyAllInBound, Azure's own default"))
        c.groups[g["name"]] = sorted(rules, key=lambda r: r.line)
        c.subnets += [(cidr(s), g["name"]) for s in g["subnets"]]
    return c
