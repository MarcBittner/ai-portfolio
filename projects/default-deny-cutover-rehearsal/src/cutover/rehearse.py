"""Play every service and every logged connection against the rules as they stand after each wave."""
import datetime as dt
from collections import defaultdict
from dataclasses import asdict, dataclass

from .asa import Asa
from .cloud import Cloud
from .estate import EVERY, Estate, Flow, Hop, Service, Trace, slices
from .net import ALL_PORTS, InputError, Packet, covers, show, show_range

RISKY = {22: "SSH", 443: "HTTPS", 445: "file shares", 1433: "SQL Server", 3389: "remote desktop"}
KEEP_DAYS = 30
MAX_CASES = 20_000


@dataclass
class Case:
    """One way to use a service: a segment, a login group and a slice of ports and addresses with one answer."""
    at: str
    packet: Packet
    group: str
    staff: bool
    src: tuple
    dst: tuple
    proto: str
    ports: tuple
    where: str


@dataclass
class Item:
    key: str
    service: Service | None
    cases: list
    flows: list


def inner(r: tuple[int, int]) -> int:
    """An ordinary address of the slice, not its network address."""
    return min(r[0] + 10, r[1])


def overlap(a: tuple, b: tuple) -> tuple | None:
    lo, hi = max(a[0], b[0]), min(a[1], b[1])
    return (lo, hi) if lo <= hi else None


def cases_of(e: Estate, s: Service, points: list, ports: list, seen: list[Flow]) -> list[Case]:
    out = []
    for seg in s.segments:
        spans = [o for h in (s.hosts or (seg.net,)) if (o := overlap(h, seg.net))]
        for group in s.groups or [""]:
            used = {f.src for f in seen if not group or group in (f.group, *e.members.get(f.group, []))}
            for span in spans:
                for src in slices(span, points):
                    for dst in slices(s.to, points):
                        for proto, wide in s.ports:
                            for cut in slices(wide, ports):
                                if len(out) >= MAX_CASES:
                                    raise InputError(f"{s.name}: more than {MAX_CASES} different cases to try. "
                                                     "Use fewer rules, or narrower addresses and ports")
                                here = next((a for a in sorted(used) if src[0] <= a <= src[1]), inner(src))
                                p = e.packet(here, dst[0] if dst[0] == dst[1] else inner(dst), proto, cut[0], group)
                                out.append(Case(seg.at, p, group, seg.kind == "staff", span, s.to, proto, wide, seg.name))
    return out


def belongs(e: Estate, f: Flow, s: Service) -> bool:
    held = {f.group, *e.members.get(f.group, [])}
    return (
        any(f.at == seg.at and seg.net[0] <= f.src <= seg.net[1] for seg in s.segments)
        and (s.hosts is None or covers(s.hosts, f.src))
        and s.to[0] <= f.dst <= s.to[1]
        and any(f.proto == proto and lo <= f.port <= hi for proto, (lo, hi) in s.ports)
        and bool(not s.groups or held & set(s.groups))
    )


def items_of(e: Estate) -> list[Item]:
    points, ports = e.points(), e.port_edges()
    seen: dict = defaultdict(list)
    strays: dict = defaultdict(list)
    for f in e.flows:
        home = next((s for s in e.services if belongs(e, f, s)), None)
        if home:
            seen[home.name].append(f)
        else:
            strays[(f.at, f.src, f.dst, f.proto, f.port, f.group)].append(f)
    out = [Item(s.name, s, cases_of(e, s, points, ports, seen[s.name]), seen[s.name]) for s in e.services]
    if sum(len(i.cases) for i in out) > MAX_CASES:
        raise InputError(f"More than {MAX_CASES} different cases to try. Use fewer rules or services")
    taken = {i.key for i in out}
    for (at, src, dst, proto, port, group), flows in strays.items():
        seg = next((g for g in e.segments if g.at == at and g.net[0] <= src <= g.net[1]), None)
        key = f"{show(src)} to {show(dst)} {proto}/{port}" + (f" as {group}" if group else "")
        if at in e.devices or key in taken:
            key += f" from {at}"
        taken.add(key)
        out.append(Item(key, None, [Case(at, e.packet(src, dst, proto, port, group), group, bool(seg and seg.kind == "staff"),
                                         (src, src), (dst, dst), proto, (port, port), seg.name if seg else at)], flows))
    return out


def days(e: Estate) -> list[str]:
    a, b = (dt.date.fromisoformat(x) for x in e.log)
    return [(a + dt.timedelta(n)).isoformat() for n in range((b - a).days + 1)]


def evidence(e: Estate, item: Item) -> dict:
    window = days(e)
    per = defaultdict(int)
    for f in item.flows:
        per[f.day] += f.sessions
    marks = [per[d] for d in window]
    hit = [d for d in window if per[d]]
    if hit:
        text = f"seen on {len(hit)} of {len(window)} days, last {hit[-1]}"
        kind = "seen"
    elif item.service and EVERY[item.service.every] > len(window):
        text = f"not in the log: it runs once a {item.service.every} and the log covers {len(window)} days"
        kind = "too short"
    else:
        text = f"listed as every {item.service.every if item.service else 'day'}, but not in the log. Ask the owner if it is still used"
        kind = "unseen"
    return {"kind": kind, "text": text, "days": marks, "sessions": sum(marks)}


def explain(e: Estate, c: Case, t: Trace, day: str, wave: int) -> str:
    """Why the last hop said no, in terms of the rule somebody probably meant to work."""
    if t.result == "lost":
        return t.note
    hop, d = t.hops[-1], e.devices[t.hops[-1].device]
    rules = d.rules(hop.came) if isinstance(d, Asa) else d.rules_for(hop.dst)
    if not hop.rule and hop.note and not hop.note.startswith(("end of ", "no rule ")):
        return f"{hop.note[0].upper()}{hop.note[1:]}."
    p = c.packet.moved(src=hop.src, dst=hop.dst)
    live = [r for r in rules if r.permit and r.line < 65000 and not 0 < r.wave <= wave]
    place = "priority" if isinstance(d, Cloud) and d.kind.startswith("Azure") else "line"
    if hop.rule:
        later = next((r for r in live if r.alive(day) and r.matches(p)), None)
        if later:
            return f"The right permit exists on {place} {later.line}, but the deny on {place} {hop.rule.line} comes first."
    lapsed = next((r for r in live if not r.alive(day) and r.matches(p)), None)
    if lapsed:
        return f"The permit on {place} {lapsed.line} " + (f"ended on {lapsed.until}." if lapsed.until else "is marked inactive.")
    if hop.src != c.packet.src:
        old = next((r for r in live if r.matches(p.moved(src=c.packet.src))), None)
        if old:
            return (f"The rule on {place} {old.line} names {show(c.packet.src)}, the address before translation. "
                    f"Here the traffic arrives as {show(hop.src)}.")
    login = next((r for r in live if r.group and r.matches(p, skip="group")), None)
    if login and not p.groups:
        return f"The rule on {place} {login.line} asks for a login in {login.group}. This traffic carries no login."
    if login:
        return f"The rule on {place} {login.line} is for {login.group}, not for {c.group}."
    port = next((r for r in live if r.matches(p, skip="ports")), None)
    if port:
        spans = ", ".join(str(a) if a == b else f"{a}-{b}" for a, b in port.ports)
        return f"The rule on {place} {port.line} allows {port.proto} {spans}, not {p.proto} {p.port}."
    src = next((r for r in live if covers(r.dst, p.dst) and r.matches(p, skip="src")), None)
    if src:
        return (f"The rule for this service allows {', '.join(show_range(x) for x in src.src[:3])}, "
                f"and this traffic comes from {show(hop.src)}.")
    if hop.rule:
        return f"The deny on {place} {hop.rule.line} takes it, and no permit was written for it."
    return "No rule was written for it. Only the old broad permit let it through."


def hop_out(h: Hop) -> dict:
    out = asdict(h) | {"src": show(h.src), "dst": show(h.dst), "rule": None}
    if h.rule:
        out["rule"] = {"line": h.rule.line, "text": h.rule.text, "broad": h.rule.wave > 0, "wave": h.rule.wave}
    return out


def trace_out(e: Estate, c: Case, t: Trace, day: str, wave: int) -> dict:
    lo, hi = c.ports
    label = f"{c.proto} {lo}" + (f"-{hi}" if hi != lo else "")
    return {"label": f"{c.where}, {label}" + (f", {c.group}" if c.group else ""), "from": c.where, "result": t.result,
            "src": show(c.packet.src), "dst": show(c.packet.dst), "group": c.group, "port": f"{c.proto} {c.packet.port}",
            "hops": [hop_out(h) for h in t.hops], "note": t.note,
            "why": "" if t.result in ("permit", "local") else explain(e, c, t, day, wave)}


def works(t: Trace) -> bool:
    return t.result in ("permit", "local")


def rule_checks(e: Estate, wave: int, day: str) -> list[dict]:
    """The rules that stay in the lists this wave touches: verified, narrow and logged."""
    verified, narrow, logged = [], [], []
    count = marked = 0
    staff = [s for s in e.segments if s.kind == "staff"]
    for name, d in e.devices.items():
        if isinstance(d, Asa):
            lists = [(k, [a.rule for a in v if a.rule], [i for i, n in d.bound.items() if n == k]) for k, v in d.lists.items()]
        else:
            lists = [(k, [r for r in v if r.line < 65000], []) for k, v in d.groups.items()]
        for label, rules, ifaces in lists:
            here = [r for r in rules if r.wave == wave]
            if not here:
                continue
            marked += len(here)
            homes = [s.net for s in staff if s.at in {f"{name}/{i}" for i in ifaces}]
            for r in rules:
                if not r.permit or r.wave or not r.alive(day):
                    continue
                count += 1
                where = f"{name}, {label} {'priority' if d.kind.startswith('Azure') else 'line' if isinstance(d, Asa) else 'rule'} {r.line}"
                if not r.group and any(overlap(h, s) for h in homes for s in r.src):
                    verified.append(where)
                if isinstance(d, Asa) and not r.log:
                    logged.append(where)
                wide = isinstance(d, Asa) and any(hi - lo > 255 for lo, hi in r.dst)
                if r.proto == "ip" or r.ports == ALL_PORTS or wide:
                    narrow.append(where)
            if d.kind.startswith("Azure"):
                default = next((r for r in d.groups[label] if r.line == 65000), None)
                if default and not any(not r.permit and r.proto == "ip" and all(covers(r.src, s[0]) and covers(r.src, s[1])
                                                                               for s in default.src) for r in rules):
                    narrow.append(f"{name}, {label}: no deny above Azure's default AllowVnetInBound, so every connected network stays allowed")
    return [
        {"name": "Marked", "ok": marked > 0, "found": [], "text": f"{marked} old permits carry the remark for this wave"},
        {"name": "Verified", "ok": not verified, "found": verified, 
         "text": "at their first firewall, rules for staff ask for a login group, not only an address"},
        {"name": "Segmented", "ok": not narrow, "found": narrow, "text": "each rule names its ports and at most a /24 as destination"},
        {"name": "Logged", "ok": not logged, "found": logged, "text": "each firewall rule that stays has the log keyword"},
    ], count


def doors(e: Estate, day: str, wave: int) -> dict:
    """A device nobody logged in to, on the last address of each staff and device segment, tries the servers."""
    targets = sorted({s.to[0] for s in e.services if s.to[0] == s.to[1]})
    tried, found = 0, []
    for seg in e.segments:
        if seg.kind not in ("staff", "devices"):
            continue
        src = seg.net[1] - 1 if seg.net[1] - seg.net[0] > 2 else seg.net[0]
        for dst in targets:
            for port in RISKY:
                t = e.trace(Packet(src, dst, "tcp", port), seg.at, day, wave)
                if t.result in ("permit", "deny"):
                    tried += 1
                    if t.result == "permit":
                        found.append(f"{seg.name} to {show(dst)} {RISKY[port]}")
    return {"tried": tried, "open": len(found), "list": found[:400]}


def rehearse(e: Estate, decisions: dict[str, str]) -> dict:
    todo = items_of(e)
    first_day = e.waves[0]["date"]
    state = {i.key: [e.trace(c.packet, c.at, first_day, 0) for c in i.cases] for i in todo}
    proof = {i.key: evidence(e, i) for i in todo}
    down = [{"name": i.key, "trace": trace_out(e, c, t, first_day, 0)} for i in todo if i.service
            for c, t in zip(i.cases, state[i.key], strict=True) if not works(t)]
    before = doors(e, first_day, 0)
    out, blocked = [], 0
    for w in e.waves:
        n, day = w["number"], w["date"]
        stops, strays, fine = [], [], []
        for i in todo:
            now = [e.trace(c.packet, c.at, day, n) for c in i.cases]
            # A case that already failed before this wave belongs to the wave that broke it.
            cut = [(c, t) for c, t, old in zip(i.cases, now, state[i.key], strict=True) if works(old) and not works(t)]
            row = {"key": i.key, "evidence": proof[i.key]}
            if i.service:
                row |= {"owner": i.service.owner, "if_cut": i.service.if_cut, "every": i.service.every}
            if cut:
                distinct = {}
                for c, t in cut:
                    last = t.hops[-1] if t.hops else None
                    distinct.setdefault((c.where, c.ports, c.proto, last and last.device, last and last.where), (c, t))
                row |= {"traces": [trace_out(e, c, t, day, n) for c, t in list(distinct.values())[:8]],
                        "part": len(cut) < sum(works(t) for t in state[i.key]) or any(not works(t) for t in state[i.key])}
                if i.service:
                    stops.append(row)
                else:
                    strays.append(row | {"decision": decisions.get(i.key, "")})
            elif any(works(t) for t in now):
                k = next(k for k, t in enumerate(now) if works(t))
                fine.append(row | {"listed": bool(i.service), "traces": [trace_out(e, i.cases[k], now[k], day, n)]})
            state[i.key] = now
        checks, count = rule_checks(e, n, day)
        after = doors(e, day, n)
        undecided = [s for s in strays if s["decision"] != "stop"]
        reasons = []
        if stops:
            unseen = sum(s["evidence"]["kind"] == "too short" for s in stops)
            reasons.append(f"{len(stops)} listed service{'s' * (len(stops) > 1)} would stop"
                           + (f", {unseen} of them never seen in the log" if unseen else ""))
        reasons += [f"{c['name']}: {len(c['found'])} rule{'s' * (len(c['found']) > 1)} left that should not be" for c in checks
                    if not c["ok"] and c["found"]]
        if not checks[0]["ok"]:
            reasons.append(f"no permit carries the remark 'cutover wave {n}', so this wave removes nothing")
        waiting = [s for s in undecided if not s["decision"]]
        kept = [s for s in undecided if s["decision"] == "keep"]
        if kept:
            reasons.append(f"{len(kept)} connection{'s' * (len(kept) > 1)} to keep for {KEEP_DAYS} days still without a rule")
        own = "HOLD" if reasons else "DECIDE" if waiting else "GO"
        if waiting:
            reasons.append(f"{len(waiting)} connection{'s' * (len(waiting) > 1)} in use that nobody has listed")
        verdict = "WAITS" if own == "GO" and blocked else own
        if verdict == "WAITS":
            reasons.append(f"ready itself, but wave {blocked} has to go first")
        if own != "GO" and not blocked:
            blocked = n
        out.append(w | {"verdict": verdict, "reasons": reasons, "stops": stops, "strays": strays, "works": fine, "checks": checks,
                        "rules_left": count, "doors": after})
    return {"log": {"from": e.log[0], "to": e.log[1], "days": len(days(e)), "lines": len(e.flows), "names": days(e)}, "waves": out,
            "doors": before, "down": down, "skipped": [s for d in e.devices.values() for s in d.skipped][:50]}
