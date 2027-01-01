"""Looks for the fewest edits that make every written path right, and for the fewest changes to hold back.

Nothing here decides that an edit is good. It proposes edits from the hop that failed, and keeps one only
when the full check, run again over every path, says so.
"""

import copy
import json
import re
import time
from collections.abc import Callable
from dataclasses import dataclass

from .check import GOOD, Checker, clean_paths, connect, ends, findings
from .network import REPLY_PORT, Estate, Leg, Subnet, first, inside, low, many
from .plan import Plan, ip, net

MAX_EDITS = 7
MAX_TRIES = 500
MAX_SECONDS = 4.0


@dataclass
class Edit:
    key: str
    address: str
    type: str
    title: str
    why: str
    change: Callable[[dict | None], dict]
    path_id: str = ""


# ---------------------------------------------------------------- proposals


def proposals(c: Checker, e: Estate, path, answer) -> list[Edit]:
    s = answer.worst(path["want"])
    if s is None:
        return []
    if path["want"] == "closed":
        return _close(c, e, s, path["port"])
    if s.dst is None:
        return _name(e, answer.name, path["to"]) if answer.name else []
    if s.request.state == "blocked":
        home = next((x for x in e.subnets.values() if inside(s.dst, x.cidrs) and _expected(e, path, x)), None)
        return _leg(c, e, s.request, s, s.subnet, home, path["port"])
    if s.reply and s.reply.state == "blocked":
        return _leg(c, e, s.reply, s, s.request.end, s.subnet, REPLY_PORT)
    return []


def _expected(e, path, x: Subnet):
    found = ends(e, path["to"])
    return not found or x.net in [s.net for s in found[0]]


def _name(e: Estate, leg: Leg, name) -> list[Edit]:
    n, zone = leg.ctx.get("net"), leg.ctx.get("zone")
    if not n or not zone or n.cloud != "azure":
        return []
    held = e.holder(low(name))
    if not held:
        return []
    (zone, group), _ = held
    owner = next(z for z in e.of("azurerm_private_dns_zone") if low(z.values.get("name")) == zone and low(z.values.get("resource_group_name")) == group)
    if leg.code in ("dns_no_link", "dns_public"):
        values = {"name": f"link-{n.name}", "resource_group_name": owner.values["resource_group_name"], "private_dns_zone_name": owner.values["name"], "virtual_network_id": n.res.values.get("id"), "registration_enabled": False}
        return [_add("azurerm_private_dns_zone_virtual_network_link", f"{slug(zone)}_{slug(n.name)}", values, f"Link {n.name} to the private zone {zone}", f"Machines in {n.name} can then look up {name}.")]
    if leg.code == "dns_no_record":
        link = next(r for z, r in e.zone_links(n) if z == leg.ctx["zone"])
        values = {"name": leg.ctx["label"], "zone_name": link.values.get("private_dns_zone_name"), "resource_group_name": link.values.get("resource_group_name"), "ttl": 300, "records": [e.address_of(name)]}
        return [_add("azurerm_private_dns_a_record", f"{slug(leg.ctx['label'])}_{slug(n.name)}", values, f"Add {name} to the zone {n.name} already uses", "A network can be linked to only one zone of this name, so the record has to go into that one.")]
    return []


def _leg(c: Checker, e: Estate, leg: Leg, s, origin: Subnet, home: Subnet | None, port) -> list[Edit]:
    code, ctx = leg.code, leg.ctx
    reply = leg is s.reply
    src, dst = (s.dst, s.src) if reply else (s.src, s.dst)
    if home is None:
        return []
    block = next((str(p) for p in home.cidrs if dst in p), None)
    if code in ("no_route", "no_host", "wrong_net", "loop"):
        at = ctx.get("subnet")
        if at is None:
            return []
        if at.net.cloud == "azure":
            out = []
            if e.gateway_for(at.net) and at.role != "gateway" and home.net.cloud == "aws":
                out.append(_route(e, at, block, home, "VirtualNetworkGateway", None))
            for a, f, fs in e.firewalls:
                if fs is not at:
                    out.append(_route(e, at, block, home, "VirtualAppliance", a, f.values.get("name")))
            return [x for x in out if x]
        return []
    if code == "tgw":
        out, r = [], ctx["route"]
        if r is not None and r.rank == 1 and e.res.get(r.by[0]):
            far = sorted({str(x) for p in c.paths if p["want"] == "open" for w in [*p["from"], p["to"]] for f in [ends(e, w)] if f for sub in f[0] if sub.net is not home.net for x in sub.cidrs if x.subnet_of(r.prefix) and x != r.prefix})
            if len(far) == 1:
                out.append(_set(e.res[r.by[0]], {"destination_cidr_block": far[0]}, f"Narrow the transit gateway route {r.prefix} to {far[0]}", f"That is the only part of it a written path needs. {home.name} ({block}) is no longer caught by it."))
        a = next((x for x in e.of("aws_ec2_transit_gateway_vpc_attachment") if x.values.get("vpc_id") == home.net.res.values.get("id")), None)
        target = a.values.get("id") if a else None
        if home.net.cloud == "azure":
            vpn = next((v for v in e.of("aws_vpn_connection") if v.values.get("transit_gateway_id") == ctx["tgw"].values.get("id")), None)
            target = vpn.values.get("transit_gateway_attachment_id") if vpn else None
        if target and not (r is not None and r.rank == 1 and str(r.prefix) == block):
            values = {"destination_cidr_block": block, "transit_gateway_attachment_id": target, "transit_gateway_route_table_id": ctx["table"], "blackhole": False}
            out.append(_add("aws_ec2_transit_gateway_route", f"to_{slug(home.name)}", values, f"Add a transit gateway route for {block} to {home.net.name}", "The longer prefix wins over the one that takes the packet away."))
        return out
    if code == "not_forwarded":
        p = ctx["peering"]
        return [_set(p, {"allow_forwarded_traffic": True}, f"Let the peering {p.values.get('name')} accept forwarded traffic", "The firewall sends traffic on that does not start in its own network.")]
    if code in ("asymmetric", "asymmetric_back"):
        out = []
        a, f, fs = next(x for x in e.firewalls if x[1] is ctx["firewall"])
        for at in [origin, *[x for x in e.subnets.values() if x.role == "gateway"]]:
            if at.net.cloud == "azure" and at is not fs and code == "asymmetric_back":
                out.append(_route(e, at, block, home, "VirtualAppliance", a, f.values.get("name")))
        if code == "asymmetric" and s.subnet.net.cloud == "azure":
            other = next((str(p) for p in origin.cidrs if src in p), None)
            out.append(_route(e, s.subnet, other, origin, "VirtualAppliance", a, f.values.get("name")))
        for at in [x for x in e.subnets.values() if x.role == "gateway"] if code == "asymmetric" else []:
            other = next((str(p) for p in origin.cidrs if src in p), None)
            out.append(_route(e, at, other, origin, "VirtualAppliance", a, f.values.get("name")))
        return [x for x in out if x]
    start = next((str(p) for p in origin.cidrs if src in p), str(src))
    if code == "nsg":
        return _nsg_rule(e, ctx["nsg"], ctx["direction"], "Allow", start, block, port, before=ctx["rule"])
    if code == "firewall" and ctx["rule"] is None:
        return _firewall_rule(e, c, ctx["firewall"], start, block, port, f"{origin.name} to {home.name}")
    if code == "sg":
        g = next((e.by_id(x) for x in ctx["groups"] if e.by_id(x)), None)
        if g:
            way = "egress" if ctx["egress"] else "ingress"
            other = block if ctx["egress"] else start
            values = {"security_group_id": g.values.get("id"), "cidr_ipv4": other, "ip_protocol": "tcp", "from_port": port, "to_port": port}
            word = "out to" if ctx["egress"] else "in from"
            return [_add(f"aws_vpc_security_group_{way}_rule", f"{slug(g.values.get('name') or 'sg')}_{port}_{slug(other)}", values, f"Let port {port} {word} {other} in security group {g.values.get('name')}", "No rule allows it now.")]
    return []


def _close(c: Checker, e: Estate, s, port) -> list[Edit]:
    out = []
    for address, collection, name in s.request.allowed:
        needs = _needs(c, e, address, collection, name)
        r = e.res[address]
        if needs:
            src, dst, ports = (sorted(x, key=_order) for x in zip(*needs, strict=True))
            src, dst, ports = (list(dict.fromkeys(x)) for x in (src, dst, ports))

            def narrow(rule, src=src, dst=dst, ports=ports):
                return {**rule, "source_addresses": src, "destination_addresses": dst, "destination_ports": [str(p) for p in ports]}

            edit = _edit_rule(r, collection, name, narrow)
            title = f"Narrow firewall rule {name} to what the written paths need"
            why = f"From {', '.join(src)} to {', '.join(dst)} on port {', '.join(str(p) for p in ports)}. Nothing else you wrote down uses it."
        else:
            edit, title = _edit_rule(r, collection, name, None), f"Remove firewall rule {name}"
            why = "No path you wrote down needs it."
        out.append(Edit(f"rule:{address}:{collection}:{name}", address, r.type, title, why, edit))
    if s.request.ignored_nsg:
        sub = s.request.ignored_nsg
        if sub.res.type == "azurerm_subnet":
            value = "Enabled" if low(sub.values.get("private_endpoint_network_policies")) == "routetableenabled" else "NetworkSecurityGroupEnabled"
            out.append(_set(sub.res, {"private_endpoint_network_policies": value}, f"Apply the network security group to private endpoints in {sub.name}", "Azure leaves it out until the subnet's network policies cover security groups."))
    end = s.request.end
    if end and end.address in e.subnet_nsg and not s.request.ignored_nsg:
        nsg = e.subnet_nsg[end.address][0]
        src = next(str(p) for p in s.subnet.cidrs if s.src in p)
        dst = next(str(p) for p in end.cidrs if s.dst in p)
        ok, _, _, rule = e.nsg_allows(end, nsg, "inbound", s.src, s.dst, port)
        if ok:
            out += _nsg_rule(e, nsg, "inbound", "Deny", src, dst, port, before=rule)
    return out


def _needs(c: Checker, e: Estate, address, collection, name):
    """(source, target, port) of every path that should be open and passes this rule, tried by address."""
    found = set()
    for p in c.paths:
        if p["want"] != "open":
            continue
        target = ends(e, p["to"])
        fixed = target[1] if target else [x for x in [ip(p["to"]) or ip(e.address_of(p["to"]) or "")] if x]
        places = [(sub, a) for sub in (target[0] if target else []) for a in (fixed or [sub.cidrs[0].network_address + 4]) if inside(a, sub.cidrs)]
        places = places or [(sub, a) for a in fixed for sub in e.subnets.values() if inside(a, sub.cidrs)]
        for w in p["from"]:
            start = ends(e, w)
            for sub in start[0] if start else []:
                a = next((x for x in start[1] if inside(x, sub.cidrs)), sub.cidrs[0].network_address + 4)
                for there, b in places:
                    got = connect(e, sub, a, b, p["port"], start[2], [], None)
                    if (address, collection, name) in got.request.allowed:
                        found.add((str(sub.cidrs[0]), str(next(x for x in there.cidrs if b in x)), p["port"]))
    return sorted(found, key=str)


def _order(x):
    return (0, x, "") if isinstance(x, int) else (1, int(net(x).network_address) if net(x) else 0, str(x))


# ---------------------------------------------------------------- building blocks


def _add(kind, name, values, title, why) -> Edit:
    address = f"{kind}.{name}"
    values = {"id": f"new:{address}#id", **values}
    return Edit(f"add:{address}", address, kind, title, why, lambda old: copy.deepcopy(values))


def _set(r, patch, title, why) -> Edit:
    return Edit(f"set:{r.address}:{json.dumps(patch, sort_keys=True)}", r.address, r.type, title, why, lambda old: {**copy.deepcopy(old or r.values), **patch})


def _route(e: Estate, at: Subnet, block, home: Subnet, hop, address, fw_name=None) -> Edit | None:
    table, _ = e.subnet_rt.get(at.address, (None, None))
    if not table or not block:
        return None
    # A route may not take away addresses that another network in reach really uses.
    for other in e.subnets.values():
        if other.net is not home.net and any(net(block).overlaps(x) for x in other.cidrs):
            return None
    name = f"to-{slug(home.name, '-')}"
    row = {"name": name, "address_prefix": block, "next_hop_type": hop, "next_hop_in_ip_address": address or ""}
    where = "the VPN gateway" if hop == "VirtualNetworkGateway" else f"the firewall {fw_name}"
    title = f"Send {block} to {where} in {table.values.get('name')}"
    why = f"{home.name} in {home.net.name} owns these addresses. The longer prefix wins over the route that takes them elsewhere."
    if any(low(r.values.get("route_table_name")) == low(table.values.get("name")) for r in e.of("azurerm_route")):
        values = {**row, "resource_group_name": table.values.get("resource_group_name"), "route_table_name": table.values.get("name"), "next_hop_in_ip_address": address}
        return _add("azurerm_route", f"{slug(table.values.get('name'))}_{slug(home.name)}", values, title, why)

    def change(old):
        v = copy.deepcopy(old or table.values)
        v["route"] = [x for x in many(v.get("route")) if x.get("name") != name] + [row]
        return v

    return Edit(f"route:{table.address}:{block}:{hop}", table.address, table.type, title, why, change)


def _nsg_rule(e: Estate, nsg, direction, access, src, dst, port, before) -> list[Edit]:
    used = {int(r.get("priority") or 0) for r, _ in e.nsg_rules(nsg, direction)}
    top = int(before.get("priority")) if before else 4097
    number = next((n for n in range(top - 1, 99, -1) if n not in used), None)
    if number is None:
        return []
    name = f"{access.lower()}-{port}-from-{slug(src, '-')}"
    values = {
        "name": name, "resource_group_name": nsg.values.get("resource_group_name"), "network_security_group_name": nsg.values.get("name"),
        "priority": number, "direction": direction.capitalize(), "access": access, "protocol": "Tcp", "source_port_range": "*",
        "destination_port_range": str(port), "source_address_prefix": src, "destination_address_prefix": dst,
    }  # fmt: skip
    title = f"{access} port {port} from {src} in network security group {nsg.values.get('name')}"
    return [_add("azurerm_network_security_rule", f"{slug(nsg.values.get('name'))}_{slug(name)}", values, title, f"Priority {number}, so it is read before the rule that decides now.")]


def _firewall_rule(e: Estate, c: Checker, fw, src, dst, port, label) -> list[Edit]:
    rules, _ = e.firewall_rules(fw)
    homes = list(dict.fromkeys((address, col) for action, _, col, address in rules if action == "allow"))
    homes.sort(key=lambda h: h[0] not in c.plan.changed)
    if not homes:
        return []
    address, collection = homes[0]
    r = e.res[address]
    rule = {"name": slug(f"{label} {port}", "-"), "protocols": ["TCP"], "source_addresses": [src], "destination_addresses": [dst], "destination_ports": [str(port)]}

    def change(old):
        v = copy.deepcopy(old or r.values)
        cols = [v] if r.type == "azurerm_firewall_network_rule_collection" else many(v.get("network_rule_collection"))
        for x in cols:
            if x.get("name") == collection:
                x["rule"] = many(x.get("rule")) + [rule]
        return v

    return [Edit(f"fwadd:{address}:{src}:{dst}:{port}", address, r.type, f"Add a firewall rule from {src} to {dst} on port {port}", "No rule allows it now, and the firewall drops the rest.", change)]


def _edit_rule(r, collection, name, fn):
    def change(old):
        v = copy.deepcopy(old or r.values)
        single = r.type == "azurerm_firewall_network_rule_collection"
        cols = [v] if single else many(v.get("network_rule_collection"))
        for x in cols:
            if x.get("name") == collection:
                x["rule"] = [fn(y) if fn and y.get("name") == name else y for y in many(x.get("rule")) if fn or y.get("name") != name]
        if not single:
            v["network_rule_collection"] = [x for x in cols if x.get("rule")]
        return v

    return change


def slug(text, sep="_") -> str:
    return re.sub(r"[^a-z0-9]+", sep, str(text).lower()).strip(sep) or "x"


# ---------------------------------------------------------------- the search


class Search:
    def __init__(self, c: Checker, start: dict):
        self.c, self.start = c, start
        self.tries, self.until = 0, time.monotonic() + MAX_SECONDS
        self.best = None

    def spent(self):
        return self.tries >= MAX_TRIES or time.monotonic() > self.until

    def changes(self, edits) -> dict:
        out = dict(self.start)
        for x in edits:
            now = out.get(x.address)
            if now is None or now.get("hold"):
                base = self.c.plan.after.get(x.address)
                old = None if base is None or (now or {}).get("hold") else base.values
            else:
                old = now["values"]
            out[x.address] = {"type": x.type, "values": x.change(old)}
        return out

    def go(self, edits, siblings, depth):
        self.tries += 1
        e, answers, verdicts = self.c.judge(self.changes(edits))
        bad = [p for p in self.c.paths if verdicts[p["id"]] not in GOOD]
        if self.best is None or len(bad) < self.best[0]:
            self.best = (len(bad), list(edits), [p["id"] for p in bad])
        if not bad:
            return (edits, siblings) if not _refused(self.c, e) else None
        if depth == 0 or self.spent():
            return None
        # A working path may not break on the way. A closed one may open for now: closing it can be the next edit.
        good = {p["id"] for p in self.c.paths if p["want"] == "open" and verdicts[p["id"]] in GOOD}
        if siblings and siblings[-1][1] - good:
            return None
        path = next((p for p in bad if verdicts[p["id"]] != "unsure"), None)
        if path is None:
            return None
        options = [o for o in proposals(self.c, e, path, answers[path["id"]]) if o.key not in {x.key for x in edits}]
        for o in options:
            o.path_id = path["id"]
            found = self.go([*edits, o], [*siblings, ([x for x in options if x is not o], good)], depth - 1)
            if found or self.spent():
                return found
        return None


def _refused(c: Checker, e: Estate) -> bool:
    return any(f["level"] == "refused" for f in findings(c.today, e))


def repair(plan: Plan, raw_paths, changes=None) -> dict:
    """The fewest edits found that make every written path right, each with other edits that would do as well."""
    c = Checker(plan, clean_paths(raw_paths))
    search = Search(c, changes or {})
    found = None
    for depth in range(MAX_EDITS + 1):
        found = search.go([], [], depth)
        if found or search.spent():
            break
    edits, siblings = found or (search.best[1], [])
    out = search.changes(edits)
    rows = []
    for i, x in enumerate(edits):
        others = []
        for alt in siblings[i][0] if siblings else []:
            swapped = search.changes([*edits[:i], alt, *edits[i + 1 :]])
            e, _, v = c.judge(swapped)
            if all(k in GOOD for k in v.values()) and not _refused(c, e):
                others.append({"title": alt.title, "why": alt.why, "changes": swapped})
        before = search.changes(edits[:i]).get(x.address) or {"values": plan.after[x.address].values if x.address in plan.after else None}
        after = search.changes(edits[: i + 1])[x.address]
        rows.append({"address": x.address, "title": x.title, "why": x.why, "path": x.path_id, "code": render(plan, x.address, x.type, before.get("values"), after["values"]), "others": others})
    left = [] if found else search.best[2]
    return {"found": bool(found), "edits": rows, "changes": out, "left": left, "tries": search.tries, "gave_up": bool(not found and search.spent())}


def hold_back(plan: Plan, raw_paths, changes=None) -> dict:
    """The fewest planned changes to leave out so that no path of today breaks and nothing closed opens."""
    c = Checker(plan, clean_paths(raw_paths))
    held = _hold(c, changes or {}, None)
    if held is None:
        return {"found": False, "held": [], "changes": changes or {}, "lost": []}
    out = {**(changes or {}), **{a: {"hold": True} for a in held}}
    _, _, v = c.judge(out)
    return {"found": True, "held": held, "changes": out, "lost": [k for k, x in v.items() if x in ("missing", "broken")]}


def cause_of(c: Checker, path, changes, until) -> list[str]:
    """The planned changes that have to go for this one path to be as it was."""
    return _hold(c, changes, {path["id"]}, until) or []


def _hold(c: Checker, start, only, until=None):
    until = until or time.monotonic() + MAX_SECONDS / 2

    def harmed(held):
        e, answers, v = c.judge({**start, **{a: {"hold": True} for a in held}}, only)
        bad = [p for p in c.paths if v.get(p["id"]) in ("breaks", "opens")]
        if not bad and only is None and _refused(c, e):
            return None, set()
        names = set()
        for p in bad[:1]:
            for answer in (answers[p["id"]], c.before[p["id"]]):
                s = answer.worst(p["want"])
                for leg in (answer.name, s and s.request, s and s.reply):
                    names |= {a for h in (leg.hops if leg else []) for a in h.by if a in c.plan.actions and c.plan.actions[a] != "no-op"}
        return bad, names

    def go(held, depth):
        bad, names = harmed(held)
        if bad == []:
            return held
        if depth == 0 or time.monotonic() > until:
            return None
        for a in sorted((names or set(c.plan.changed)) - set(held)):
            found = go(sorted({*held, *together(c.plan, a)}), depth - 1)
            if found is not None:
                return found
        return None

    for depth in range(5):
        found = go([], depth)
        if found is not None or time.monotonic() > until:
            return found
    return None


def together(plan: Plan, address) -> set[str]:
    """What has to be held back with a change: the other half of a peering, and whatever needs a resource it makes."""
    out, todo = set(), [address]
    while todo:
        a = todo.pop()
        if a in out or plan.actions.get(a, "no-op") == "no-op":
            continue
        out.add(a)
        r = plan.after.get(a)
        if r and r.type == "azurerm_virtual_network_peering":
            here = low(str(r.values.get("virtual_network_name")))
            there = low(str(r.values.get("remote_virtual_network_id"))).rsplit("/", 1)[-1]
            for x in plan.after.values():
                if x.type == r.type and low(x.values.get("virtual_network_name")) == there and low(str(x.values.get("remote_virtual_network_id"))).rsplit("/", 1)[-1] == here:
                    todo.append(x.address)
        if plan.actions[a] == "create":
            mark = f"new:{a}#"
            todo += [x.address for x in plan.after.values() if x.address != a and mark in json.dumps(x.values, default=str)]
    return out


# ---------------------------------------------------------------- what to write in the code


def render(plan: Plan, address, kind, old, new) -> str:
    """The edit as Terraform for a new block, or as removed and added lines for a changed one."""
    names = {low(r.values.get("id")): r.address for r in [*plan.before.values(), *plan.after.values()] if isinstance(r.values.get("id"), str)}

    def text(v):
        if isinstance(v, str) and low(v) in names:
            return names[low(v)] + ".id"
        return json.dumps(v)

    if old is None:
        label = address.split(".", 1)[1]
        keys = [k for k, v in new.items() if k != "id" and v is not None]
        width = max(len(k) for k in keys)
        return "\n".join([f'resource "{kind}" "{label}" {{', *[f"  {k.ljust(width)} = {text(new[k])}" for k in keys], "}"])
    lines = [f"# {address}"]
    _diff(old, new, "", lines)
    return "\n".join(lines)


def _diff(old, new, where, lines):
    if isinstance(old, dict) and isinstance(new, dict):
        label = where + (f"{new['name']}: " if where and isinstance(new.get("name"), str) else "")
        for k in new:
            if old.get(k) != new[k]:
                if isinstance(new[k], list) and any(isinstance(x, dict) for x in [*new[k], *many(old.get(k))]):
                    _blocks(k, many(old.get(k)), new[k], label, lines)
                else:
                    lines.append(f"- {label}{k} = {json.dumps(old.get(k))}")
                    lines.append(f"+ {label}{k} = {json.dumps(new[k])}")


def _blocks(key, old, new, label, lines):
    was = {x.get("name"): x for x in old if isinstance(x, dict)}
    now = {x.get("name"): x for x in new if isinstance(x, dict)}
    for name in was:
        if name not in now:
            lines.append(f'- {label}{key} "{name}" (the whole block)')
    for name, x in now.items():
        if name not in was:
            lines.append(f"+ {label}{key} {{")
            lines += [f"+   {k} = {json.dumps(v)}" for k, v in x.items() if v not in (None, "")]
            lines.append("+ }")
        else:
            _diff(was[name], x, label + f"{key} ", lines)


__all__ = ["repair", "hold_back", "cause_of", "first"]
