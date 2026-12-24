"""Runs a guide word for word on a machine, stops where the person would stop, and tries edits to the guide."""
import copy
import re

from .guide import PLACEHOLDER, meaning, parse
from .host import HARMLESS, Result
from .trace import LAPTOP, open_session, ssh_login

ROLES = {"private": ("lan", "the private interface"), "uplink": ("wan", "the interface to the internet")}
MAX_COMMANDS = 200
MAX_TRIALS = 60
# Names people give to devices they create: renaming them to an interface of the machine would be wrong.
CREATED = re.compile(r"^(wg|br|bond|tun|tap|vxlan|vlan|docker|veth|dummy|gre|ppp)[\w-]*$|\.\d+$")


def walk(text, machine):
    g, host = parse(text), machine.host()
    names = {k: meaning(v, machine.uplink, machine.private) for k, v in g.names.items()}
    out = {"title": g.title, "steps": [], "finding": None, "restart": "not reached", "names": names}
    count, unknown = 0, []  # commands typed so far that the model does not know
    for s in g.steps:
        step = {"number": s.number, "title": s.title, "state": "not reached", "commands": []}
        out["steps"].append(step)
        if out["finding"]:
            continue
        states = set()
        for at, b in enumerate(s.blocks):
            if b.kind != "bash":
                continue
            shown = next((x for x in s.blocks[at + 1:at + 2] if x.kind == "text"), None)
            printed = []
            for first, last, raw in b.commands:
                count += 1
                if count > MAX_COMMANDS:
                    states.add("not judged")
                    break
                row = {"line": first, "last": last, "raw": raw, "where": b.where}
                step["commands"].append(row)
                finding = _type_in(host, machine, g, names, raw, b, row, shown, printed, unknown)
                states.add(row["state"])
                if finding:
                    out["finding"] = {"step": s.number, "line": first, "last": last, "command": row.get("typed", raw), **finding}
                    break
            else:
                if shown:
                    finding = _compare(host, g, names, shown, printed, unknown)
                    states.add(printed[-1][1]["state"] if printed else "not judged")
                    if finding:
                        out["finding"] = {"step": s.number, **finding}
            if out["finding"]:
                break
        if out["finding"]:
            if unknown and out["finding"]["kind"] != "placeholder":
                out["finding"]["why"] += f" The command \"{unknown[0]}\" before it was not judged and may change this."
            step["state"] = "locked out" if out["finding"]["kind"] == "lockout" else "stuck"
        else:
            step["state"] = "not judged" if "not judged" in states or not step["commands"] else "ok"
    if not out["finding"] and any(s["commands"] for s in out["steps"]):
        lost = _restart(host)
        out["restart"] = "lost" if lost else "not judged" if unknown else "ok"
        if lost:
            out["finding"] = {"step": None, "kind": "restart", "title": "A restart loses settings",
                              "why": "These settings were made in the running system. No step stores them so that they come back after a restart.",
                              "lost": [x["text"] for x in lost], "state": lost, "hops": []}
    return out


def _fill(raw, names):
    return PLACEHOLDER.sub(lambda m: names.get(m[1]) or m[0], raw)


def _type_in(host, machine, g, names, raw, block, row, shown, printed, unjudged):
    """One command. Fills `row` with what the reader sees and returns a finding if they cannot go on."""
    unknown = next((n for n in PLACEHOLDER.findall(raw) if not names.get(n)), None)
    if unknown:
        row.update(state="stuck", output="")
        told = unknown in names
        return {"kind": "placeholder", "name": unknown, "hops": [],
                "title": f"The guide {'does not say what to fill in' if told else 'never explains'}{' for' if told else ''} <{unknown}>",
                "why": "The reader has to guess what belongs here. \"Before you start\" is the place to say it."}
    typed = _fill(raw, names)
    r = host.run(typed, block.where)
    if r.missing_device and _named(r.missing_device, unjudged):
        r = Result(True, f"{r.missing_device} comes from a command that was not judged.", "skipped")
    row.update(typed=typed, output=r.output, state={"ran": "ok", "failed": "stuck", "skipped": "not judged"}[r.kind])
    printed.append((r, row))
    if r.kind == "skipped":
        unjudged.append(typed.split("\n")[0][:80])
    if r.kind == "failed":
        if r.missing_device:
            return _wrong_name(host, r.missing_device)
        return {"kind": "command", "title": "This command fails", "why": f"The machine answers: {r.output}", "hops": []}
    if not r.ok and not (shown and _failure_shown(g, names, shown, r)):
        if unjudged:
            row.update(state="not judged", output=f"The model gets no answer here, but \"{unjudged[0]}\" was not judged.")
            return None
        row["state"] = "stuck"
        return _failed_test(host, g, names, r, unjudged)
    if block.where == "gateway" and not machine.console:
        login = ssh_login(host)
        if not login.ok:
            row["state"] = "locked out"
            return {"kind": "lockout", "title": "This command locks the reader out", "reason": login.reason,
                    "why": login.hops[-1]["text"], "hops": login.hops, "chain": login.detail.get("chain"),
                    "session": open_session(host)}
    return None


def _named(name, commands):
    return any(re.search(rf"(?<![\w.-]){re.escape(name)}(?![\w.-])", c) for c in commands)


def _wrong_name(host, name, cause=None):
    """`cause` is the step and the line of a rule that names the device and was accepted all the same."""
    have = " and ".join(host.links)
    why = f"The reader's machine has {have}, and no earlier step creates {name}."
    title = f"There is no {name} on the reader's machine"
    from_step, from_line = cause or (None, None)
    if cause:
        title = f"A rule in step {from_step} names {name}, and the reader has no {name}"
        why = f"The rule was accepted without an error, but it never matches. {why}"
    return {"kind": "device", "name": name, "title": title, "why": why, "hops": [],
            "from_step": from_step, "from_line": from_line}


def _failed_test(host, g, names, r, unjudged):
    t = r.trace
    # A rule that would have matched but for an interface that does not exist is the cause, wherever it was typed.
    for rule, (what, values, _) in t.detail.get("near", []):
        ghost = next((v for v in values if v not in host.links and not v.endswith("*") and v != "lo"), None) \
            if what in ("in", "out") else None
        if ghost and not _named(ghost, unjudged) and _would_match(host, rule, t.detail["packet"], what):
            where = next(((s.number, at) for s in g.steps for b in s.blocks for first, last, _ in b.commands
                          if "nft" in "\n".join(g.lines[first:last + 1]) or "table" in "\n".join(g.lines[first:last + 1])
                          for at in range(first, last + 1) if _named(ghost, [_fill(g.lines[at], names)])), None)
            return {**_wrong_name(host, ghost, where), "hops": t.hops}
    return {"kind": "test", "title": "The test in the guide fails", "why": t.hops[-1]["text"], "reason": t.reason,
            "hops": t.hops, "chain": t.detail.get("chain"), "packet": t.detail.get("packet")}


def _would_match(host, rule, packet, side):
    from .nft import _hit
    others = [x for x in rule["tests"] if x[0] != side]
    return bool(rule["verdict"]) and rule["verdict"][0] not in ("drop", "reject") and all(_hit(x, packet) for x in others)


def _flat(text):
    return " ".join(text.split())


def _facts(line):
    """What counts in a line of ping or ip output. Times, MTU, MAC and IPv6 addresses differ on every machine."""
    if m := re.search(r"\b(\d+) packets transmitted, (\d+) received", line):
        sent, got = int(m[1]), int(m[2])
        return {("ping", "none" if not got else "all" if got == sent else "some")}
    if m := re.match(r"(?:\d+: )?([^\s:@]+)(?:@\S+)?(?:: <.*\bstate (\S+)| (UP|DOWN|UNKNOWN)\b(.*))", line):
        if m[1] == "lo":
            return set()
        return {("link", m[1], m[2] or m[3])} | {("address", a) for a in re.findall(r"(?<!\S)\d+(?:\.\d+){3}/\d+", m[4] or "")}
    if m := re.match(r"inet (\S+)", line):
        return set() if m[1].startswith("127.") else {("address", m[1])}
    if (m := re.match(r"(default|\d+(?:\.\d+){3}(?:/\d+)?)((?: (?:via|dev) \S+)+)", line)):
        return {("route", m[1], m[2])}
    return set()


def _shown_lines(g, names, shown):
    lines = [_flat(_fill(x, names)) for x in g.lines[shown.first:shown.last + 1]]
    return [x for x in lines if x.strip(".")]


def _failure_shown(g, names, shown, r):
    """The guide itself shows that this test fails."""
    known = set().union(*map(_facts, r.output.split("\n")))
    return any(_facts(x) & known or re.search(r"timed out|refused|unreachable|no route|fail", x, re.IGNORECASE)
               for x in _shown_lines(g, names, shown))


def _missing_line(g, names, shown, printed):
    """The first shown line this machine does not print, and whether anything could be compared at all."""
    output = [_flat(x) for r, _ in printed for x in r.output.split("\n")]
    known = set().union(*map(_facts, output))
    words = [re.sub(r"^\s*sudo\s+", "", row["typed"]).split(" ")[0].rsplit("/", 1)[-1] for _, row in printed]
    # The model prints these commands in short, or not at all. Only the facts in them can be compared.
    loose = any(w in HARMLESS or w in ("ping", "nc", "curl", "ip") for w in words)
    judged = any(w in ("ping", "nc", "curl") for w in words)
    for want in _shown_lines(g, names, shown):
        want = re.sub(r"\bcounter packets \d+ bytes \d+", "counter", want)
        facts = _facts(want)
        if any(want in x for x in output) or facts and facts <= known:
            judged = True
        elif facts or not loose:
            return want, True
    return None, judged


def _compare(host, g, names, shown, printed, unjudged):
    if not printed or any(r.kind == "skipped" for r, _ in printed):
        return None
    want, judged = _missing_line(g, names, shown, printed)
    r, row = printed[-1]
    if not want or unjudged:
        if (want or not judged) and _shown_lines(g, names, shown):
            row["state"] = "not judged"
        return None
    row["state"] = "stuck"
    down = next((d for d, x in host.links.items() if not x["up"] and d in want and "UP" in want.split()), None)
    why = f"The guide shows \"{want}\". The reader sees \"{_flat(r.output) or 'nothing'}\"."
    if down:
        why += f" The interface {down} is switched off, and no step switches it on."
    return {"kind": "output", "line": row["line"], "last": row["last"], "command": row["typed"], "down": down, "hops": [],
            "title": "The reader sees something else than the guide shows", "why": why, "shown": [shown.first, shown.last],
            "output": r.output}


def _restart(host):
    """What the finished machine has and the restarted one has not."""
    after = copy.deepcopy(host)
    after.boot()
    lost = []
    for d, x in host.links.items():
        for a in x["addresses"]:
            if a not in after.links[d]["addresses"]:
                lost.append({"what": "address", "dev": d, "value": a, "text": f"the address {a} on {d}"})
        if x["up"] and not after.links[d]["up"]:
            lost.append({"what": "link", "dev": d, "text": f"{d} is switched off again"})
    for r in host.routes:
        if r not in after.routes:
            lost.append({"what": "route", **r, "text": f"the route to {'everywhere' if r['net'] == '0.0.0.0/0' else r['net']}"})
    if host.forwarding and not after.forwarding:
        lost.append({"what": "forwarding", "text": "forwarding between the interfaces"})
    if host.nft.tables and host.nft.text() != after.nft.text():
        n = sum(len(c.rules) for t in host.nft.tables.values() for c in t.values())
        lost.append({"what": "rules", "text": f"the firewall and NAT, {n} rule{'' if n == 1 else 's'}" if n else "the nftables tables"})
    return lost


# Edits to the guide

def analyse(text, reader, author):
    mine, theirs = walk(text, reader), walk(text, author)
    fixes, tried = [], []
    if mine["finding"]:
        good = []
        for n, (label, edited, about) in enumerate(_edits(text, parse(text), mine, reader, author)):
            if n >= MAX_TRIALS:
                break
            if edited == text:
                continue
            after = walk(edited, reader)
            f = after["finding"]
            broken = f and (f["kind"] == "command" or _same_door(mine["finding"], f))
            worse = _progress(walk(edited, author))[0] < _progress(theirs)[0]
            if _progress(after) > _progress(mine) and not broken and not worse:
                size = edited.count("\n") - text.count("\n")
                good.append(((-_progress(after)[0], size, n), {"label": label, "guide": edited, "about": about,
                                                              "reaches": _reaches(after)}))
            elif f:
                tried.append({"label": label, "result": f"Step {f['step']}: {f['title'].lower()}. {f['why']}"
                              if f["step"] is not None else f["title"]})
        fixes = [x for _, x in sorted(good, key=lambda x: x[0])[:3]]
    finding = mine["finding"] and {k: v for k, v in mine["finding"].items() if k not in ("packet", "state", "chain")}
    return {"title": mine["title"], "reader": mine, "author": theirs, "finding": finding, "fixes": fixes, "tried": _distinct(tried)}


def _distinct(tried):
    return list({t["result"]: t for t in reversed(tried)}.values())[::-1][:3]


def _same_door(before, after):
    """The lockout only happens a line later: that is no repair."""
    return bool(after) and before["kind"] == after["kind"] == "lockout" and before["chain"] == after["chain"]


def _progress(run):
    """How far somebody gets: by steps, then by commands inside the step, then the restart."""
    done = sum(len(s["commands"]) for s in run["steps"] if s["state"] in ("ok", "not judged"))
    full = sum(s["state"] in ("ok", "not judged") for s in run["steps"])
    partly = next((sum(c["state"] == "ok" for c in s["commands"]) for s in run["steps"] if s["state"] in ("stuck", "locked out")), 0)
    return full, partly if full < len(run["steps"]) else 0, run["restart"] in ("ok", "not judged"), -done if run["finding"] else 0


def _reaches(run):
    f = run["finding"]
    if not f:
        return "The reader then gets to the end, and the settings survive a restart."
    return f"The next problem is then in step {f['step']}." if f["step"] is not None else "The reader then gets through all steps."


def _edits(text, g, run, reader, author):
    f = run["finding"]
    kind = f["kind"]
    if kind in ("device", "placeholder"):
        if kind == "device" and CREATED.search(f["name"]) and f["name"] not in (author.uplink, author.private):
            return
        roles = ["private", "uplink"]
        if f["name"] == author.uplink or re.search(r"wan|out|pub|uplink|ext", f["name"], re.IGNORECASE):
            roles.reverse()
        if f["name"] in (author.uplink, author.private):
            roles = roles[:1]
        for role in roles:
            yield _name_it(g, f["name"], role, kind == "placeholder")
    elif kind == "output":
        if f["down"]:
            yield _link_up(g, run, f, f["down"])
        a, b = f["shown"]
        lines = g.lines[:a] + [_unfill(x, run["names"]) for x in f["output"].split("\n")] + g.lines[b + 1:]
        yield "Show the output the reader gets", "\n".join(lines), "The guide then shows what this machine prints."
    elif kind == "lockout":
        yield from _keep_ssh(g, f)
    elif kind == "test":
        yield from _repair_test(g, run, f, reader)
    elif kind == "restart":
        fix = _persist(g, run, f, reader)
        if fix:
            yield fix


def _name_it(g, name, role, placeholder):
    short, words = ROLES[role]
    new = name if placeholder else short
    lines = list(g.lines)
    if not placeholder:
        lines = [re.sub(rf"(?<![\w.<-]){re.escape(name)}(?![\w.>-])", f"<{new}>", x) for x in lines]
    told = next((n for n, x in enumerate(g.lines[g.before[0]:g.before[1] + 1], g.before[0]) if f"<{new}>" in x), None) \
        if g.before else None
    entry = f"- `<{new}>`: {words}. `ip -br link` lists the names."
    if told is not None:
        lines[told] = entry
    elif g.before:
        lines.insert(g.before[1] + 1, entry)
    else:
        at = g.steps[0].line
        lines[at:at] = ["## Before you start", "", entry, ""]
    return (f"Explain <{new}> before the first step", "\n".join(lines),
            f"{'It' if placeholder else name + ' becomes <' + new + '>, which'} stands for {words}, whatever its name on the reader's machine.")


def _unfill(text, names):
    for k, v in names.items():
        if v:
            text = re.sub(rf"(?<![\w.-]){re.escape(v)}(?![\w.-])", f"<{k}>", text)
    return text


def _insert(g, after_line, new):
    return "\n".join(g.lines[:after_line + 1] + new + g.lines[after_line + 1:])


def _find(g, names, wanted):
    """Last command whose text, with the names filled in, matches."""
    return next((c for s in reversed(g.steps) for b in reversed(s.blocks) for c in reversed(b.commands)
                 if re.search(wanted, _fill(c[2], names))), None)


def _link_up(g, run, f, device):
    command = _unfill(f"ip link set {device} up", run["names"])
    at = _find(g, run["names"], rf"^\s*ip\b.*\baddr\w*\s+add\b.*\bdev\s+{re.escape(device)}\b")
    line = at[1] if at and at[1] < f["line"] else f["line"] - 1
    return f"Add the missing command: {command}", _insert(g, line, [command]), "It switches the interface on right after it gets its address."


def _ends(g, after_line):
    """Where a command can go after each step that comes later: the end of the step's last command block."""
    for s in g.steps:
        blocks = [b for b in s.blocks if b.kind == "bash" and b.where == "gateway" and b.commands]
        if blocks and blocks[-1].commands[-1][1] > after_line:
            yield s.number, blocks[-1].commands[-1][1]


def _drop_block(lines, first, last):
    """Take lines out, and the empty code fence they may leave behind."""
    out = lines[:first] + lines[last + 1:]
    if first > 0 and first < len(out) and out[first - 1].lstrip().startswith("```") and out[first].lstrip().startswith("```"):
        del out[first - 1:first + 1]
    return out


def _keep_ssh(g, f):
    first, last = f["line"], f["last"]
    own = g.lines[first:last + 1]
    raw = "\n".join(own)
    for number, end in _ends(g, last):
        lines = g.lines[:end + 1] + own + g.lines[end + 1:]
        yield f"Move the command after step {number}", "\n".join(_drop_block(lines, first, last)), \
            "The reader stays connected until the way in is open."
    chain = f.get("chain")
    if f["reason"] == "reply-route":
        yield "Keep a route to the reader first", _insert(g, first - 1, [f"ip route add {LAPTOP}/32 via 198.51.100.1"]), \
            "The answers to the reader's own address keep the old way."
    if not chain:
        return
    family, table, name = chain
    allow = f"nft add rule {family} {table} {name} " + ("tcp dport 22 accept" if name != "output" and f["reason"] == "input-drop"
                                                        else "ct state established,related accept")
    if len(own) == 1 and re.search(r"policy\s+drop", raw):
        softer = re.sub(r"policy\s+drop", "policy accept", raw)
        harder = f"nft add chain {family} {table} {name} '{{ policy drop ; }}'"
        for number, end in [*_ends(g, last), *([(None, last)] if not list(_ends(g, last)) else [])]:
            for extra in ([], [allow]):
                lines = [*g.lines[:first], softer, *g.lines[last + 1:end + 1], *extra, harder, *g.lines[end + 1:]]
                where = f"after step {number}" if number else "last"
                yield (f"Start with policy accept, switch to drop {where}" + (", and allow SSH" if extra else ""), "\n".join(lines),
                       "The chain exists for the rules, and the door closes only when they are in.")
    elif len(own) > 1:
        # A ruleset in one file: the rule belongs right behind the policy of the chain that dropped it.
        inside = False
        for n in range(first, last + 1):
            inside = inside or bool(re.search(rf"\bchain\s+{re.escape(name)}\b", g.lines[n]))
            if inside and re.search(r"policy\s+drop", g.lines[n]):
                rule = " " * (len(g.lines[n]) - len(g.lines[n].lstrip())) + allow.split(f" {name} ", 1)[1]
                yield "Allow SSH in the ruleset", _insert(g, n, [rule]), "The rule is loaded together with the policy, so there is no gap."
                break


def _repair_test(g, run, f, reader):
    names, before = run["names"], f["line"] - 1
    reason = f["reason"]

    def add(commands, wanted=None):
        """Behind the related command if there is one, else in a block of its own before the test."""
        commands = [_unfill(c, names) for c in commands]
        at = _find(g, names, wanted) if wanted else None
        if at and at[1] < f["line"]:
            return _insert(g, at[1], commands)
        on_app = any(b.where == "app" and b.first <= f["line"] <= b.last for s in g.steps for b in s.blocks)
        return _insert(g, before - 1, ["```bash", *commands, "```", ""]) if on_app else _insert(g, before, commands)

    if reason == "link-down":
        yield _link_up(g, run, f, reader.private)
    elif reason == "no-forwarding":
        command = "sysctl -w net.ipv4.ip_forward=1"
        yield f"Add the missing command: {command}", add([command]), "The gateway passes packets on only when this is set."
    elif reason == "no-gateway-address":
        yield "Give the gateway the address the app server uses", add([f"ip addr add 10.30.0.1/24 dev {reader.private}",
                                                                    f"ip link set {reader.private} up"]), "The app server sends to 10.30.0.1."
    elif reason == "no-nat":
        yield "Add the missing NAT rule", add(["nft add table ip nat", "nft add chain ip nat postrouting '{ type nat hook postrouting priority 100 ; }'",
                                             f"nft add rule ip nat postrouting oifname \"{reader.uplink}\" masquerade"]), \
            "The internet can then answer to the gateway's own address."
    elif f.get("chain"):
        family, table, chain = f["chain"]
        p = f["packet"]
        if p["ct"] == "established":
            rule = "ct state established,related accept"
        elif chain and p.get("in") and p.get("out"):
            rule = f"iifname \"{p['in']}\" oifname \"{p['out']}\" accept"
        else:
            rule = {"icmp": "icmp type echo-request accept"}.get(p["proto"], f"{p['proto']} dport {p.get('dport')} accept")
        command = f"nft add rule {family} {table} {chain} {rule}"
        yield f"Add the missing rule: {_unfill(rule, names)}", \
            add([command], rf"\bnft\s+add\s+(rule|chain)\s+{family}\s+{re.escape(table)}\s+{re.escape(chain)}\b"), \
            "The answers to a connection need a rule too." if p["ct"] == "established" else "No rule let this packet through."


def _persist(g, run, f, reader):
    names, lost = run["names"], f["state"]
    if any(x["what"] == "route" and x["net"] == "0.0.0.0/0" for x in lost):
        return None  # The installer's own file already sets a default route. Two of them need a person.
    out = []
    devices = {}
    for x in lost:
        if x["what"] in ("address", "link", "route"):
            devices.setdefault(x["dev"], {"addresses": [], "routes": []})
        if x["what"] == "address":
            devices[x["dev"]]["addresses"].append(x["value"])
        if x["what"] == "route" and x.get("via"):
            devices[x["dev"]]["routes"].append((x["net"], x["via"]))
    if devices:
        out += ["cat > /etc/netplan/60-gateway.yaml <<'EOF'", "network:", "  version: 2", "  ethernets:"]
        for d, x in devices.items():
            out += [f"    {d}:", f"      addresses: [{', '.join(x['addresses'])}]"]
            if x["routes"]:
                out += ["      routes:"] + [f"        - {{ to: {net}, via: {via} }}" for net, via in x["routes"]]
        out.append("EOF")
    what = {x["what"] for x in lost}
    if "forwarding" in what:
        out.append("echo 'net.ipv4.ip_forward=1' > /etc/sysctl.d/60-gateway.conf")
    if "rules" in what:
        out += ["nft list ruleset > /etc/nftables.conf", "systemctl enable nftables"]
    number = g.steps[-1].number + 1
    end = max([b.last + 1 for b in g.steps[-1].blocks] or [g.steps[-1].line])
    step = ["", f"## {number}. Keep it after a restart", "", "```bash", *[_unfill(x, names) for x in out], "```"]
    text = _insert(g, end, step)
    for d in devices:
        if d not in names.values():
            text = _name_it(parse(text), d, "private" if d == reader.private else "uplink", False)[1]
    return f"Add step {number}: keep it after a restart", text, "It writes the addresses, forwarding and rules to disk."

