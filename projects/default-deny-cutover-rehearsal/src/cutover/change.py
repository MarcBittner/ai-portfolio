"""The commands for one wave and the commands back, as a difference between the running files and the draft."""
import difflib
import json
import shlex
from dataclasses import dataclass

from .asa import Asa, same
from .estate import load
from .net import ADDED, WAVE, InputError


@dataclass
class Entry:
    text: str
    before: bool
    after: bool


def merged(old: list, new: list, wave: int) -> list[Entry]:
    """Both versions of a list in one order. Lines another wave adds or removes are left to that wave."""
    out = []
    # A line that a wave moves is added there with that wave's mark. It leaves its old place in the same wave, with its remark.
    added = {same(text): number for text, _, number in new if number and " remark " not in text}
    kept = {x[0] for x in new}
    leaves = {}
    for k, (text, _, number) in enumerate(old):
        if not number and " remark " not in text and same(text) in added:
            leaves[k] = added[same(text)]
            if k and " remark " in old[k - 1][0] and old[k - 1][0] not in kept:
                leaves[k - 1] = leaves[k]

    def put(items, was: bool, will: bool, start: int = 0):
        for k, (text, gone_in, added_in) in enumerate(items, start):
            here = was or 0 < added_in < wave
            stays = will and not added_in > wave
            if was and not will and k in leaves:
                here, stays = wave <= leaves[k], wave < leaves[k]
            out.append(Entry(text, here and not 0 < gone_in < wave, stays and not 0 < gone_in <= wave))
    m = difflib.SequenceMatcher(a=[(x[0], x[2]) for x in old], b=[(x[0], x[2]) for x in new], autojunk=False)
    for tag, a, b, c, d in m.get_opcodes():
        if tag == "equal":
            put(new[c:d], True, True)
        else:
            put(old[a:b], True, False, a)
            put(new[c:d], False, True)
    return [x for x in out if x.before or x.after]


def turn(entries: list[Entry]) -> list[Entry]:
    return [Entry(x.text, x.after, x.before) for x in entries]


def access_list(entries: list[Entry]) -> list[str]:
    """New lines first, then the removals, so there is no moment without a rule for a service that stays."""
    commands, gone = [], set()
    leaving = {same(x.text): x.text for x in entries if x.before and not x.after and " remark " not in x.text}
    for k, x in enumerate(entries):
        if x.after and not x.before:
            if " remark " not in x.text and (twin := leaving.get(same(x.text))):
                # The ASA refuses a second copy of a line, so a line that only moves is taken out first.
                commands.append("no " + twin)
                gone.add(twin)
            at = 1 + sum(1 for y in entries[:k] if (y.before and y.text not in gone) or y.after)
            _, name, rest = x.text.split(" ", 2)
            commands.append(f"access-list {name} line {at} {rest}")
    commands += ["no " + x.text for x in entries if x.before and not x.after and x.text not in gone]
    return commands


def play(lines: list[str], commands: list[str]) -> list[str]:
    """What the ASA has after the commands; used to check each script before it is shown."""
    lines = list(lines)
    for c in commands:
        if c.startswith("no "):
            if c[3:] not in lines:
                raise InputError(f"the script removes a line that is not there: {c[3:]}")
            lines.remove(c[3:])
        else:
            _, name, _, at, rest = c.split(" ", 4)
            if not rest.startswith("remark ") and same(f"access-list {name} {rest}") in {same(x) for x in lines}:
                raise InputError(f"{name} already has this line, and an ASA refuses a second copy: {rest}")
            lines.insert(int(at) - 1, f"access-list {name} {rest}")
    return lines


def triples(d: Asa, name: str) -> list:
    return [(" ".join(a.text.split()), a.wave, a.added) for a in d.lists.get(name, [])]


def ranges_block(text: str) -> dict[str, list[str]]:
    out, name = {}, ""
    for line in text.splitlines():
        if line.startswith("time-range "):
            name = line.strip()
            out[name] = [name]
        elif name and line.startswith(" "):
            out[name].append(line.rstrip())
        else:
            name = ""
    return out


def outside(text: str) -> list[str]:
    known = {line for block in ranges_block(text).values() for line in block}
    return [line.rstrip() for line in text.splitlines()
            if line.strip() and not line.startswith(("access-list ", "!", ":")) and line.rstrip() not in known]


def firewall(name: str, old: Asa, new: Asa, was: str, now: str, wave: int) -> dict | None:
    forward, back = [], []
    for label in list(dict.fromkeys([*old.lists, *new.lists])):
        entries = merged(triples(old, label), triples(new, label), wave)
        for script, side in ((forward, entries), (back, turn(entries))):
            commands = access_list(side)
            if play([x.text for x in side if x.before], commands) != [x.text for x in side if x.after]:
                raise InputError(f"{name}: the script for {label} does not lead to the rehearsed rules")
            script += commands
    notes = []
    if outside(was) != outside(now):
        notes.append("Something outside the access lists differs from the running file. It is not in this script.")
    if not forward and not notes:
        return None
    blocks = {k: v for k, v in ranges_block(now).items() if k not in ranges_block(was)
              and any(c.startswith("access-list") and c.endswith(k) for c in forward)}
    head = [line for v in blocks.values() for line in [*v, "exit"]]
    tail = [f"no {k}" for k in blocks]
    notes.append("Connections that are open stay open until they close. Run 'clear conn' for the moved segments, or the wave is not tested.")
    return {"device": name, "kind": "Cisco ASA, configure terminal", "forward": head + forward, "back": back + tail, "notes": notes}


def ours(about: str, wave: int, was: bool, will: bool) -> tuple[bool, bool]:
    gone, added = (int(m[1]) if (m := tag.search(about)) else 0 for tag in (WAVE, ADDED))
    here = was or 0 < added < wave
    return here and not 0 < gone < wave, will and not added > wave and not 0 < gone <= wave


def rest(data: dict) -> dict:
    """The file without the rules a script is written for."""
    if "SecurityGroups" not in data:
        return data | {"networkSecurityGroups": [{k: v for k, v in g.items() if k != "securityRules"} for g in data["networkSecurityGroups"]]}
    groups = []
    for g in data["SecurityGroups"]:
        others = [{k: v for k, v in p.items() if k != "IpRanges"} for p in g["IpPermissions"]
                  if any(v for k, v in p.items() if k not in ("IpProtocol", "FromPort", "ToPort", "IpRanges"))]
        groups.append(g | {"IpPermissions": others})
    return data | {"SecurityGroups": groups}


def cloud(name: str, was: str, now: str, wave: int) -> dict | None:
    old, new = json.loads(was), json.loads(now)
    adds, removes = [], []  # (command that adds, command that removes)
    if "SecurityGroups" in new:
        kind = "AWS CLI"

        def flat(data):
            return {(g["GroupId"], p["IpProtocol"], p.get("FromPort"), p.get("ToPort"), r["CidrIp"]): r.get("Description", "")
                    for g in data["SecurityGroups"] for p in g["IpPermissions"] for r in p.get("IpRanges", [])}

        def pair(key, about):
            group, proto, lo, hi, net = key
            p = {"IpProtocol": proto} | ({} if proto == "-1" else {"FromPort": lo, "ToPort": hi})
            p["IpRanges"] = [{"CidrIp": net, "Description": about}]
            body = f"--group-id {shlex.quote(group)} --ip-permissions {shlex.quote(json.dumps([p]))}"
            return f"aws ec2 authorize-security-group-ingress {body}", f"aws ec2 revoke-security-group-ingress {body}"
    else:
        kind = "Azure CLI"

        def flat(data):
            return {(g["name"], json.dumps(r, sort_keys=True)): r.get("description", "") for g in data["networkSecurityGroups"]
                    for r in g["securityRules"]}

        def pair(key, about):
            r = json.loads(key[1])
            where = f"-g \"$RESOURCE_GROUP\" --nsg-name {shlex.quote(key[0])} -n {shlex.quote(r['name'])}"

            def many(one, more):
                return " ".join(shlex.quote(str(x)) for x in (r.get(more) or [r.get(one)]))
            return (f"az network nsg rule create {where} --priority {int(r['priority'])} --direction {shlex.quote(r.get('direction', 'Inbound'))}"
                    f" --access {shlex.quote(r['access'])} --protocol {shlex.quote(r['protocol'])}"
                    f" --source-address-prefixes {many('sourceAddressPrefix', 'sourceAddressPrefixes')}"
                    f" --destination-address-prefixes {many('destinationAddressPrefix', 'destinationAddressPrefixes')}"
                    f" --destination-port-ranges {many('destinationPortRange', 'destinationPortRanges')}"
                    f" --description {shlex.quote(about)}", f"az network nsg rule delete {where}")
    a, b = flat(old), flat(new)
    for key in list(dict.fromkeys([*b, *a])):
        about = b.get(key, a.get(key, ""))
        before, after = ours(about, wave, key in a, key in b)
        if after and not before:
            adds.append(pair(key, about))
        elif before and not after:
            removes.append(pair(key, about))
    notes = []
    if rest(old) != rest(new):
        notes.append("Something other than an address rule differs from the running file. It is not in this script.")
    if not adds and not removes and not notes:
        return None
    return {"device": name, "kind": kind, "forward": [x[0] for x in adds] + [x[1] for x in removes],
            "back": [x[0] for x in removes] + [x[1] for x in adds], "notes": notes}


def script(running: dict[str, str], draft: dict[str, str], wave: int) -> dict:
    old, new = load(running), load(draft)
    if not 1 <= wave <= len(new.waves):
        raise InputError(f"There is no wave {wave} in plan.yaml")
    parts = []
    for name, d in new.devices.items():
        file = name + (".cfg" if isinstance(d, Asa) else ".json")
        if name not in old.devices:
            raise InputError(f"{file} has no running version to compare with. Press 'Use these files as running' first")
        part = firewall(name, old.devices[name], d, running[file], draft[file], wave) if isinstance(d, Asa) else cloud(
            name, running[file], draft[file], wave)
        if part:
            parts.append(part)
    return {"wave": wave, "parts": parts}
