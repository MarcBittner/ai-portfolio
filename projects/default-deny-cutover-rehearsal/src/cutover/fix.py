"""Write the smallest rules that keep the services of one wave, in the language and at the place each device needs."""
import datetime as dt
import json

from . import asa
from .asa import MONTHS, Asa
from .cloud import Cloud
from .estate import Estate, load
from .net import InputError, show_range
from .rehearse import KEEP_DAYS, Case, items_of, works


class Unfixable(Exception):
    pass


def shifted(c: Case, hop) -> tuple:
    """The service's own source range as this hop sees it, after translation."""
    move = hop.src - c.packet.src
    return c.src[0] + move, c.src[1] + move


def cidr_of(r: tuple) -> str:
    text = show_range(r)
    if "-" in text:
        raise Unfixable(f"{text} is not one network, so one rule cannot name it")
    return text if "/" in text else f"{text}/32"


def write_asa(e: Estate, d: Asa, c: Case, hop, text: str, about: str, until: str) -> tuple[str, str, bool]:
    if hop.came not in d.bound:
        raise Unfixable(f"{hop.came} on {hop.device} has no access list; bind one with access-group first")
    if not hop.rule and not hop.note.startswith("end of "):
        raise Unfixable(hop.note)
    name = d.bound[hop.came]
    staff_here = c.staff and c.at == f"{hop.device}/{hop.came}"
    if staff_here and not c.group:
        raise Unfixable("this traffic comes from staff without a login group, and a rule by address alone would trust the location again")
    span = f"KEEP-{until}" if until else ""
    try:
        rule = asa.write(name, c.proto, shifted(c, hop), c.dst, c.ports, c.group if staff_here else "", span)
    except InputError as err:
        raise Unfixable(str(err)) from None
    lines = text.splitlines()
    entries = d.lists[name]
    if hop.rule:
        k = next(k for k, a in enumerate(entries) if a.row == hop.rule.line)
        # A remark describes the line under it, so the new rule goes above both.
        while k and entries[k - 1].rule is None:
            k -= 1
        at = entries[k].row - 1
        # The ASA refuses a second copy of a line. The right permit that stands too low is moved, with its remark.
        low = next((k for k, a in enumerate(entries) if a.rule and a.row > hop.rule.line and asa.same(a.text) == asa.same(rule)), None)
    else:
        at, low = entries[-1].row, None
    if low is not None:
        first = low - (entries[low - 1].rule is None and (low + 1 == len(entries) or entries[low + 1].rule is None))
        del lines[entries[low].row - 1]
        if first < low:
            del lines[entries[first].row - 1]
    lines[at:at] = [f"access-list {name} remark {about}", rule]
    if span and span not in d.ends:
        day = dt.date.fromisoformat(until)
        top = next(k for k, line in enumerate(lines) if line.startswith("access-list "))
        lines[top:top] = [f"time-range {span}", f" absolute end 23:59 {day.day:02d} {MONTHS[day.month - 1].capitalize()} {day.year}", "!"]
    where = "above the deny" if hop.rule else "at the end"
    if low is not None:
        where = f"line {entries[low].row} moves above the deny on line {hop.rule.line}"
    return "\n".join(lines) + "\n", f"{hop.device}, {name}, {where}: {rule}", low is not None


def write_cloud(d: Cloud, c: Case, hop, text: str, about: str) -> tuple[str, str]:
    data = json.loads(text)
    src = cidr_of(shifted(c, hop))
    if d.kind.startswith("AWS"):
        if hop.dst not in d.hosts:
            raise Unfixable(hop.note)
        group = d.group_of(hop.dst)
        g = next(g for g in data["SecurityGroups"] if g["GroupId"] == group)
        g["IpPermissions"].append({"IpProtocol": c.proto, "FromPort": c.ports[0], "ToPort": c.ports[1],
                                   "IpRanges": [{"CidrIp": src, "Description": about}]})
        note = f"{hop.device}, {group}: allow {c.proto} {c.ports[0]}" + (f"-{c.ports[1]}" if c.ports[1] > c.ports[0] else "") + f" from {src}"
    else:
        name = d.group_of(hop.dst)
        g = next(g for g in data["networkSecurityGroups"] if g["name"] == name)
        used = {r["priority"] for r in g["securityRules"] if r.get("direction", "Inbound") == "Inbound"}
        order = next((n for n in range(min(hop.rule.line, 4097) - 1, 99, -1) if n not in used), None)
        if order is None or any(order < r.line < hop.rule.line and not r.permit for r in d.groups[name]):
            raise Unfixable(f"{name} has no free priority above {hop.rule.line}")
        g["securityRules"].append({
            "name": f"added-{order}", "priority": order, "direction": "Inbound", "access": "Allow", "protocol": c.proto.capitalize(),
            "sourceAddressPrefix": src, "destinationAddressPrefix": cidr_of(c.dst),
            "destinationPortRange": str(c.ports[0]) if c.ports[0] == c.ports[1] else f"{c.ports[0]}-{c.ports[1]}", "description": about})
        note = f"{hop.device}, {name}, priority {order}: allow {c.proto} {g['securityRules'][-1]['destinationPortRange']} from {src}"
    return json.dumps(data, indent=2) + "\n", note


def write_rules(files: dict[str, str], wave: int, decisions: dict[str, str]) -> dict:
    files = dict(files)
    e = load(files)
    if not 1 <= wave <= len(e.waves):
        raise InputError(f"There is no wave {wave} in plan.yaml")
    day = e.waves[wave - 1]["date"]
    until = (dt.date.fromisoformat(day) + dt.timedelta(KEEP_DAYS)).isoformat()
    added, left = [], []
    for want in [i for i in items_of(e) if i.service or decisions.get(i.key) == "keep"]:
        # Today's answer decides what this wave owes: a service that is already down is not repaired in passing.
        owed = [c for c in want.cases if works(e.trace(c.packet, c.at, day, wave - 1))]
        about = f"added for wave {wave}: {want.key}" + ("" if want.service else f", temporary until {until}")
        for c in owed:
            for _ in range(8):
                t = e.trace(c.packet, c.at, day, wave)
                if works(t):
                    break
                try:
                    if t.result == "lost":
                        raise Unfixable(t.note)
                    hop, d = t.hops[-1], e.devices[t.hops[-1].device]
                    file = hop.device + (".cfg" if isinstance(d, Asa) else ".json")
                    moved = False
                    if isinstance(d, Asa):
                        text, note, moved = write_asa(e, d, c, hop, files[file], about, "" if want.service else until)
                    else:
                        text, note = write_cloud(d, c, hop, files[file], about)
                    if any(a["file"] == file and a["note"] == note for a in added):
                        raise Unfixable("the rule was written and still does not match")
                except Unfixable as why:
                    left.append({"key": want.key, "why": str(why)})
                    break
                files[file] = text
                added.append({"file": file, "key": want.key, "note": note, "moved": moved})
                e = load(files)
    seen, unique = set(), []
    for row in left:
        if (row["key"], row["why"]) not in seen:
            seen.add((row["key"], row["why"]))
            unique.append(row)
    return {"files": files, "added": added, "left": unique}
