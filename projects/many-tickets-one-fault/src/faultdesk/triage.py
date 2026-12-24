"""Turns broken paths into a short list of faults, writes a fix for each, and rehearses any proposed change."""
import copy
from ipaddress import IPv4Address

from . import dhcp, ios
from .evidence import Network, read
from .ios import Interface, long_name
from .trace import Cause, World, text

LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
DHCP = "DHCP"


class Refused(Exception):
    """A change that must not be applied."""


def run(net: Network, change: dict) -> list[dict]:
    if change["target"] == DHCP:
        return dhcp.apply(net, change["text"])
    sw = net.switches.get(change["target"].upper())
    if not sw:
        raise Refused(f"There is no log of {change['target']}, so nothing can be tested on it.")
    return ios.apply(sw, change["text"])


def load(files: dict[str, str], changes: list[dict]) -> tuple[World, World]:
    """The network as collected, and as it is after the changes accepted so far."""
    start = now = World(read(files))
    for c in changes:
        net = copy.deepcopy(now.net)
        if any(r["level"] == "error" for r in run(net, c)):
            raise Refused("An earlier change no longer fits these files. Undo it first.")
        now = World(net, now.assigned)
    return start, now


# Faults

def group(world: World) -> list[tuple[Cause, list[str]]]:
    """One entry for each cause, with every device it stops, worst first."""
    found: dict[tuple, tuple[Cause, list[str]]] = {}
    for tag, v in world.verdicts.items():
        for c in v.causes:
            cause, tags = found.setdefault(c.key, (copy.copy(c), []))
            if tag not in tags:
                tags.append(tag)
            for part in ("missing", "vlans", "flows"):
                if part in c.info:
                    cause.info = cause.info | {part: cause.info[part] | c.info[part]}
            cause.refs = cause.refs + [r for r in c.refs if r not in cause.refs]
    order = [t.asset for t in world.net.tickets]

    def rank(item):
        tickets = [i for i, a in enumerate(order) if a in item[1]]
        return -len(item[1]), -len(tickets), min(tickets, default=len(order)), str(item[0].key)
    return sorted(found.values(), key=rank)


def letters(start: World, now: World) -> dict[tuple, str]:
    keys = [c.key for c, _ in group(start)]
    keys += [c.key for c, _ in group(now) if c.key not in keys]
    return {k: LETTERS[i] if i < 26 else LETTERS[i // 26 - 1] + LETTERS[i % 26] for i, k in enumerate(keys)}


def change(target, *lines, why="", before="", then=""):
    return {"target": target, "text": "\n".join(lines), "why": why, "before": before, "then": then}


def describe(world: World, c: Cause) -> dict:
    """The words, the fix and the usual shortcut for one cause."""
    i, out = c.info, {"visit": False, "fix": None, "shortcut": None, "reply": "It works again now."}
    replug = "Unplug the network cable for ten seconds and plug it back in, so that the device asks for a new address."

    def interface(sw, port, *lines, **more):
        return change(sw, f"interface {long_name(port)}", *(f" {x}" for x in lines), **more)

    def say(title, why, where, **more):
        out.update(title=title, why=why, where=where, **more)

    match c.kind:
        case "trunk":
            vlans = ",".join(map(str, sorted({v for _, _, v in i["missing"]} or i["vlans"])))
            names = " and ".join(world.vlan_name(v) for v in sorted(i["vlans"]))
            (a, p), (b, q) = i["ends"]
            far = b if a == world.router.name else a
            if not i["plain"]:
                say(f"{names} is tagged differently on {a} {p} and {b} {q}",
                    "One end sends this VLAN with a tag, the other expects it without one.", f"{a} {p} and {b} {q}")
            else:
                ends = sorted({(s, x) for s, x, _ in i["missing"]}, key=lambda e: e[0] != world.router.name)
                sw, port = ends[0]
                say(f"{names} does not reach {far}",
                    f"The link between {a} {p} and {b} {q} does not carry VLAN {vlans}. The ports are up and the other VLANs "
                    f"on the link still work, so phones or printers next to a dead PC can be fine.",
                    " and ".join(f"{s} {x}" for s, x in ends),
                    reply="The link between your desk and the server room was missing a setting. It is corrected. " + replug)
                mine = ",".join(str(v) for s, x, v in sorted(i["missing"]) if (s, x) == (sw, port))
                out["fix"] = interface(
                    sw, port, f"switchport trunk allowed vlan add {mine}",
                    why="“add” keeps the VLANs that are already on the trunk.",
                    before="You type this on the core switch, so you can take it back in the same session." if
                    sw == world.router.name else "Type “reload in 10” first and “reload cancel” when it works. If the line "
                    "cuts you off, the switch restarts with its saved configuration.",
                    then=f"The other end, {ends[1][0]} {ends[1][1]}, needs the same change next." if len(ends) > 1 else "")
                out["shortcut"] = interface(sw, port, f"switchport trunk allowed vlan {mine}",
                                            why="The same line without “add”. It is accepted without a warning.")
        case "err_disabled":
            guard = i["reason"] == "bpduguard"
            say(f"{i['switch']} {i['port']} switched itself off" + (f" ({i['reason']})" if i["reason"] else ""),
                "BPDU guard shuts a desk port as soon as another switch is plugged into it. That protects the floor from a "
                "loop." if guard else "The switch closed this port after an error and keeps it closed until someone opens it.",
                f"{i['switch']} {i['port']}", visit=True, reply="The port of your desk is open again. Please do not plug a "
                "switch or hub into it. Tell us what you need to connect and we will add a port.")
            out["fix"] = interface(i["switch"], i["port"], "shutdown", "no shutdown",
                                   why="An err-disabled port needs both lines, in this order.",
                                   before="Go to the desk first and take the extra switch off. Otherwise the port closes again "
                                          "within seconds." if guard else "Find and remove the cause first.")
        case "port_shutdown":
            say(f"{i['switch']} {i['port']} is shut down", "Somebody closed this port in the configuration.",
                f"{i['switch']} {i['port']}")
            out["fix"] = interface(i["switch"], i["port"], "no shutdown",
                                   why="The rehearsal assumes that the cable is still plugged in.",
                                   before="Ask why it was closed. A port can be shut on purpose.")
        case "port_down":
            say(f"{i['switch']} {i['port']} has no link", "The switch sees nothing on this port: a loose cable, a patch that "
                "was pulled, or a device that is switched off. No command fixes that.", f"{i['switch']} {i['port']}", visit=True)
        case "wrong_vlan":
            say(f"{i['asset']} is on a port that belongs to VLAN {i['vlan']}",
                f"{i['switch']} {i['port']} is not set up for this device. The other {i['others']} devices of type "
                f"{i['type']} are in VLAN {i['home']}.", f"{i['switch']} {i['port']}",
                reply="The network socket at your new desk is set up now. " + replug)
            out["fix"] = interface(i["switch"], i["port"], "switchport mode access", f"switchport access vlan {i['home']}",
                                   why="Puts the socket in the same VLAN as the other devices of this kind.")
        case "vlan_missing":
            say(f"VLAN {i['vlan']} does not exist on {i['switch']}", "Ports and trunks can name a VLAN that the switch does not "
                "have. It then drops the traffic without an error.", i["switch"], reply="It is corrected. " + replug)
            out["fix"] = change(i["switch"], f"vlan {i['vlan']}")
        case "gateway":
            say(f"VLAN {i['vlan']} has no working gateway", f"Vlan{i['vlan']} on {i['switch']} "
                + ("is shut down." if i["shut"] else "has no address."), f"{i['switch']} Vlan{i['vlan']}")
            if i["shut"]:
                out["fix"] = interface(i["switch"], f"Vlan{i['vlan']}", "no shutdown")
        case "relay":
            wrong = f"It relays to {i['helpers'][0]}, and no server in the inventory has that address." if i["helpers"] else \
                "It has no “ip helper-address” line."
            say(f"VLAN {i['vlan']} cannot ask for addresses", wrong + " Devices that hold a lease still work, new ones do "
                "not.", f"{i['switch']} Vlan{i['vlan']}", reply="It is corrected. " + replug)
            if i["server"]:
                out["fix"] = interface(i["switch"], f"Vlan{i['vlan']}", *(f"no ip helper-address {h}" for h in i["helpers"]),
                                       f"ip helper-address {i['server']}", why="The server that the other VLANs use.")
        case "scope":
            s = i["scope"]
            say(f"The DHCP server has no active scope for {i['network']}", "Requests from this VLAN get no answer.", "DHCP server")
            if s:
                out["fix"] = change(DHCP, f"Set-DhcpServerv4Scope -ScopeId {s.id} -State Active")
        case "scope_full":
            scope_full(world, i["scope"], i, out, replug)
        case "acl":
            acl(world, i, out)
        case "address":
            say(f"{i['asset']} has an address from another network", f"Its fixed address {i['ip']} does not belong to "
                f"{i['network']}, where its port is.", i["asset"], visit=True)
        case "route":
            say(f"{i['switch']} has no route to {i['target']}", "The switch does not know where to send this traffic. The next "
                "hop is not in the files, so no fix is suggested.", i["switch"])
        case "unlinked":
            say(f"{i['switch']} has no known link to {i['router']}", "“show cdp neighbors” in the logs names no path between "
                "them. The link is down, or a log is missing.", i["switch"], visit=True)
        case "unplaced":
            say(f"{i['asset']} cannot be found on any switch", "No switch has seen its MAC address, and the inventory names no "
                "known port for it.", i["asset"], visit=True)
    return out


def scope_full(world, s, i, out, replug):
    name = s.name or s.id
    known = {a.mac for a in world.net.assets.values()}
    guests = sum(x.scope == s.id and x.current and x.mac not in known for x in world.net.leases)
    out.update(title=f"The address pool “{name}” is used up", where="DHCP server",
               why=f"All {s.size} addresses of scope {s.id} are leased. Devices that already hold one work, every new one gets "
                   f"nothing." + (f" {guests} of the leases belong to devices that are not in the inventory, such as visitors' "
                                  "laptops." if guests else ""), reply="There were no free network addresses left for this room. There are now. " + replug)
    taken = {int(IPv4Address(ip)) for ip in world.fixed}
    taken |= {int(IPv4Address(p.ip[0])) for sw in world.net.switches.values() for p in sw.interfaces.values() if p.ip}
    top = int(s.network.broadcast_address)
    end = s.end
    while end + 1 < top and end + 1 not in taken and end - s.end < 200:
        end += 1
    base = f"Set-DhcpServerv4Scope -ScopeId {s.id} -StartRange {text(s.start)} -EndRange "
    if end > s.end:
        stop = f" {text(end + 1)} is in use as a fixed address, so the pool ends before it." if end + 1 in taken else ""
        out["fix"] = change(DHCP, base + text(end), why=f"Adds {end - s.end} addresses.{stop}",
                            before="Fixed addresses that are missing from the inventory cannot be seen here. Ping the new "
                                   "range before you open it.",
                            then="A shorter lease time keeps a room for visitors from filling up again.")
    if top - 1 > end:
        out["shortcut"] = change(DHCP, base + text(top - 1), why="Opens the pool up to the end of the network.")


def acl(world, i, out):
    acl, flows = world.router.acls[i["acl"]], sorted(i["flows"], key=lambda f: (f[1] or 0, f[0].dst, f[0].dport))
    seq, side = i["seq"], i["side"]
    hit = f"Entry {seq}" if seq else "The hidden deny at the end"
    moved = [f[1] for f in flows if f[1]]
    what = "blocks the answers of" if i["answer"] else "blocks"
    p = flows[0][0]
    who = (p.src, p.sport) if i["answer"] else (p.dst, p.dport)
    asset = world.fixed.get(text(who[0]))
    service = f"{p.proto.upper()} {who[1]} {'from' if i['answer'] else 'to'} {asset.tag if asset else text(who[0])}"
    out.update(title=f"Access list {acl.name} {what} {service}", where=f"{i['switch']} {i['port']}",
               why=(f"{hit} stops it before entry {moved[0]}, which would allow it, is ever read. An access list is read from "
                    "the top and the first match decides." if moved else f"{hit} stops it, and no entry allows it.")
               + (" The request gets through, but an access list on a switch does not remember it, so the answer needs its own "
                  "entry." if i["answer"] else ""),
               reply="A security rule was blocking this service. It is corrected. Please try again.")
    lines, seen = [], set()
    limit = seq or max((e.seq for e in acl.entries), default=0) + 10
    below = max((e.seq for e in acl.entries if e.seq < limit), default=0)
    moved_entries = {e.seq: e for e in acl.entries if e.seq in moved}
    wanted = [moved_entries[s].text for s in dict.fromkeys(moved)]
    for f, later in flows:
        if later is None:
            a, b = (f"host {text(f.src)} eq {f.sport}", "any established" if f.established and f.proto == "tcp" else "any") \
                if i["answer"] else ("any", f"host {text(f.dst)} eq {f.dport}")
            if f.dst == int(IPv4Address("255.255.255.255")):
                b = "any eq bootps"
            elif not i["answer"] and f.dst == int(IPv4Address("203.0.113.10")):
                b = f"any eq {f.dport}"
            line = f"permit {f.proto} {a} {b}"
            if line not in seen:
                seen.add(line)
                wanted.append(line)
    if seq and limit - below - 1 < len(wanted):
        # No numbers are free above the deny, so the deny itself moves below what it hides.
        blocker = next(e for e in acl.entries if e.seq == seq)
        lines += [f" no {seq}"]
        end = max(e.seq for e in acl.entries)
        lines += [f" {end + 10 * (n + 1)} {w}" for n, w in enumerate(w for w in wanted if w in seen)]
        lines += [f" {end + 10 * (len(seen) + 1)} {blocker.text}"]
    else:
        first = limit - len(wanted) if seq else limit
        lines += [f" no {s}" for s in dict.fromkeys(moved)] + [f" {first + n} {w}" for n, w in enumerate(wanted)]
    out["fix"] = change(i["switch"], f"ip access-list {'standard' if acl.standard else 'extended'} {acl.name}", *lines,
                        why="Moves the existing entry above the one that hides it. Nothing new is allowed." if moved and not seen
                        else "Allows exactly the service that has to work.",
                        before="" if moved and not seen else "This allows something new. Have it approved first.")
    out["shortcut"] = change(i["switch"], f"interface {long_name(i['port'])}", f" no ip access-group {acl.name} {side}",
                             why="Takes the whole access list off.")


# Reports

def ref_json(r):
    return {"file": r.file, "line": r.line, "text": r.text}


def trace_json(world: World, tag: str) -> dict | None:
    v = world.verdicts.get(tag)
    return v and {"asset": tag, "steps": [vars(s) for s in v.steps],
                  "checks": [{"name": n, "ok": ok} for n, ok, _ in v.checks]}


def faceplates(world: World, marks: dict[tuple, str]) -> list[dict]:
    here: dict[tuple, list[str]] = {}
    for tag, (at, _, _) in world.attached.items():
        if at:
            here.setdefault((at.switch, at.port.name), []).append(tag)
    cut = {(s, p): marks[c.key] for c, _ in group(world) if c.kind == "trunk" for s, p in c.info["ends"]}
    out = []
    for sw in world.net.switches.values():
        ports = []
        for name, p in sw.interfaces.items():
            if name.startswith(("Vlan", "Lo", "Po")):
                continue
            tags = here.get((sw.name, name), [])
            found = next((marks[c.key] for t in tags for c in world.verdicts[t].causes), None)
            ports.append({"name": name, "up": p.up, "assets": tags, "letter": found or cut.get((sw.name, name)),
                          "uplink": (sw.name, name) in world.uplinks, "vlan": "trunk" if p.mode == "trunk" else str(p.access),
                          "status": p.status})
        out.append({"name": sw.name, "core": sw is world.router, "ports": ports})
    return sorted(out, key=lambda s: not s["core"])


def report(files: dict[str, str], changes: list[dict]) -> dict:
    start, now = load(files, changes)
    net, marks = now.net, letters(start, now)
    faults = []
    waiting = {t.asset for t in net.tickets}
    for c, tags in group(now):
        words = describe(now, c)
        faults.append({"letter": marks[c.key], "kind": c.kind, **words, "evidence": [ref_json(r) for r in c.refs],
                       "trace": trace_json(now, tags[0]),
                       "devices": [{"asset": t, "user": net.assets[t].user, "type": net.assets[t].type,
                                    "ticket": t in waiting} for t in tags],
                       "tickets": [t.id for t in net.tickets if now.verdicts.get(t.asset) and now.verdicts[t.asset].causes
                                   and now.verdicts[t.asset].causes[0].key == c.key]})
    tickets = []
    for t in net.tickets:
        v, was = now.verdicts.get(t.asset), start.verdicts.get(t.asset)
        state, letter, reply = "unknown", None, ""
        if v and v.causes:
            state, letter = "fault", marks[v.causes[0].key]
        elif v and was.causes:
            state, letter = "fixed", marks[was.causes[0].key]
            reply = describe(start, was.causes[0])["reply"]
        elif v:
            state = "clean" if v.checks else "unchecked"
        a = net.assets.get(t.asset)
        tickets.append({"id": t.id, "opened": t.opened, "asset": t.asset, "text": t.text, "state": state, "letter": letter,
                        "user": a.user if a else "", "reply": reply, "trace": trace_json(now, t.asset)})
    drift = [{"asset": a.tag, "recorded": f"{a.switch} {a.port}", "seen": f"{at[0]} {at[1]}"}
             for a in net.assets.values() if (at := now.seen.get(a.mac)) and at[:2] != (a.switch, a.port)]
    known = {a.mac for a in net.assets.values()}
    unlisted = [{"mac": ".".join((m[:4], m[4:8], m[8:])), "switch": s, "port": p, "vlan": v}
                for m, (s, p, v) in now.seen.items() if m not in known]
    judged = [t for t, v in now.verdicts.items() if v.checks or v.causes]
    return {"faults": faults, "tickets": tickets, "switches": faceplates(now, marks), "policy": now.policy(), "drift": drift,
            "unlisted": unlisted, "gaps": net.gaps, "devices": len(judged),
            "down": sum(bool(now.verdicts[t].causes) for t in judged), "targets": [*net.switches, DHCP]}


# Rehearsal

def normal(net: Network) -> tuple:
    """What a rollback has to restore: the configuration, not the state of the lamps."""
    out = []
    for name, sw in net.switches.items():
        ports = {n: copy.copy(p) for n, p in sw.interfaces.items()}
        for p in ports.values():
            p.status = ""
        plain = {n: p for n, p in ports.items() if p != Interface(n, status="")}
        out.append((name, plain, sw.vlans, sw.acls, sorted(sw.routes), sw.routing))
    return out, net.scopes, net.leases


def rollback(old: Network, new: Network, target: str) -> dict:
    lines = dhcp.undo(old, new) if target == DHCP else ios.undo(old.switches[target], new.switches[target])
    back = copy.deepcopy(new)
    clean = not lines or all(r["level"] != "error" for r in run(back, {"target": target, "text": "\n".join(lines)}))
    note = ""
    if len(old.leases) != len(new.leases):
        note = "A removed lease cannot be put back. The device gets an address when it asks again."
    elif not lines:
        note = "No saved line changes, so there is nothing to take back."
    return {"text": "\n".join(lines), "proven": clean and normal(back) == normal(old), "note": note}


def rehearse(files: dict[str, str], changes: list[dict], proposal: dict) -> dict:
    start, before = load(files, changes)
    net = copy.deepcopy(before.net)
    target = DHCP if proposal["target"].upper() == DHCP else proposal["target"].upper()
    proposal = {"target": target, "text": proposal["text"]}
    lines = run(net, proposal)
    out = {"target": target, "text": proposal["text"], "lines": lines, "fixed": [], "fixed_tickets": [], "broken": [],
           "opened": [], "conflicts": [], "lost_switches": [], "next_faults": [], "rollback": None, "record": ""}
    if not lines or any(r["level"] == "error" for r in lines):
        return out | {"verdict": "not_tested"}
    after = World(net, before.assigned)
    marks = letters(start, before)
    marks |= {k: v for k, v in letters(start, after).items() if k not in marks}
    moved = {}
    for tag, new in after.verdicts.items():
        old = before.verdicts[tag]
        a = {"asset": tag, "user": new.asset.user, "type": new.asset.type}
        lost = [n for (n, ok, _), (_, was, _) in zip(new.checks, old.checks) if was and not ok]
        if old.causes and not new.causes:
            out["fixed"].append(a)
        elif lost or (new.causes and not old.causes):
            out["broken"].append(a | {"checks": lost, "why": describe(after, new.causes[0])["title"]})
        elif old.causes and new.causes[0].key != old.causes[0].key:
            moved.setdefault(new.causes[0].key, (new.causes[0], []))[1].append(tag)
    out["fixed_tickets"] = [t.id for t in net.tickets if t.asset in {f["asset"] for f in out["fixed"]}]
    out["next_faults"] = [{"kind": c.kind, "title": describe(after, c)["title"], "devices": tags} for c, tags in moved.values()]
    for old, new in zip(before.policy(), after.policy()):
        if fresh := [a for a in new["open"] if a not in old["open"]]:
            out["opened"].append({"check": new["check"], "assets": fresh, "to": new["to"], "port": new["port"]})
    out["conflicts"] = conflicts(before, after)
    out["lost_switches"] = sorted(before.managed() - after.managed())
    same = normal(before.net) == normal(net) and not out["fixed"]
    out["verdict"] = ("refused" if out["broken"] or out["opened"] or out["conflicts"] or out["lost_switches"] else
                      "safe" if out["fixed"] else "no_effect" if same else "step")
    out["rollback"] = rollback(before.net, net, target)
    out["record"] = record(before, out)
    return out


def conflicts(before: World, after: World) -> list[str]:
    owners = {int(IPv4Address(ip)): a.tag for ip, a in after.fixed.items()}
    owners |= {int(IPv4Address(p.ip[0])): f"{sw.name} {p.name}" for sw in after.net.switches.values()
               for p in sw.interfaces.values() if p.ip}
    out = []
    for old, new in zip(before.net.scopes, after.net.scopes):
        for ip, tag in sorted(owners.items()):
            if new.start <= ip <= new.end and not old.start <= ip <= old.end:
                out.append(f"The new range includes {text(ip)}, the fixed address of {tag}. Sooner or later two devices would "
                           "have the same address.")
    return out


def record(before: World, t: dict) -> str:
    """The change record that goes with the tickets."""
    verdict = {"safe": "Safe in rehearsal", "step": "Breaks nothing, closes no ticket by itself", "refused": "REFUSED",
               "no_effect": "No effect"}[t["verdict"]]
    tickets = {x.id: x for x in before.net.tickets}
    parts = [f"CHANGE RECORD: {t['target']}", f"Rehearsal: {verdict}", "", "Commands", t["text"], "",
             f"Devices that work again: {len(t['fixed'])}",
             *(f"  {f['asset']} {f['user']}".rstrip() for f in t["fixed"]), "", f"Tickets to close: {len(t['fixed_tickets'])}",
             *(f"  {i} {tickets[i].asset}: {tickets[i].text}" for i in t["fixed_tickets"])]
    for title, rows in (("Would stop working", [f"{b['asset']}: {b['why']}" for b in t["broken"]]),
                        ("Would be opened", [f"{o['check']} ({len(o['assets'])} devices)" for o in t["opened"]]),
                        ("Conflicts", t["conflicts"]), ("Switches out of reach", t["lost_switches"])):
        if rows:
            parts += ["", title, *(f"  {r}" for r in rows)]
    back = t["rollback"]
    parts += ["", "Rollback" + (" (rehearsed, restores the old configuration)" if back["proven"] and back["text"] else ""),
              *([back["text"]] if back["text"] else []), *([back["note"]] if back["note"] else [])]
    if t["target"] != DHCP:
        parts += ["", "Type “write memory” only after the devices above work."]
    return "\n".join(parts) + "\n"


def accept(files: dict[str, str], changes: list[dict], proposal: dict) -> dict:
    t = rehearse(files, changes, proposal)
    if t["verdict"] not in ("safe", "step"):
        raise Refused({"refused": "This change would break something, so it is not applied.",
                       "no_effect": "This change alters nothing, so it is not applied.",
                       "not_tested": "A line was not understood, so the change is not applied."}[t["verdict"]])
    return report(files, [*changes, {"target": t["target"], "text": t["text"]}])
