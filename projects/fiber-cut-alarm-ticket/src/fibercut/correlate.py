"""Root cause by topology: a cause explains an alarm only if the alarming thing depends on it; the fewest causes win;
among equals the fewer connections that should have complained and did not, the better; what stays equal is a tie."""

import re
from dataclasses import dataclass
from itertools import combinations

from .network import Inventory

LINE = re.compile(r"^<(\d{1,3})>1 (\S+) (\S+) \S+ \S+ (\S+) \[alarm@32473((?: \w+=\"[^\"]*\")*)\] (.*)$")
PARAM = re.compile(r'(\w+)="([^"]*)"')
LINK_ALARMS = {"OPTICAL_LOS", "LINK_DOWN", "ADJ_DOWN"}
MAX_CAUSES = 3


@dataclass
class Alarm:
    line: str
    host: str
    msgid: str
    at: str = ""
    link: str | None = None
    circuit: str | None = None
    why: str = ""


def parse(lines, inv: Inventory):
    ports = {}
    for link in inv.links.values():
        ports[(f"rtr-{link.a.lower()}.example.net", link.a_port)] = link.id
        ports[(f"rtr-{link.b.lower()}.example.net", link.b_port)] = link.id
    out = []
    for line in lines:
        m = LINE.match(line)
        if not m:
            out.append(Alarm(line, "", "UNREADABLE", why="not a readable syslog line"))
            continue
        _, at, host, msgid, params, _ = m.groups()
        p = dict(PARAM.findall(params))
        a = Alarm(line, host, msgid, at)
        if msgid in LINK_ALARMS:
            a.link = ports.get((host, p.get("port")))
            a.why = "" if a.link else "the records show no connection on this port"
        elif msgid in ("CKT_DOWN", "CKT_ON_SPARE") and p.get("circuit") in inv.circuits:
            a.circuit = p["circuit"]
        else:
            a.why = "a fault inside one device, not a cable or connection"
        out.append(a)
    return out


def depends(alarm: Alarm, broken: set, inv: Inventory) -> bool:
    if alarm.link:
        return alarm.link in broken
    if alarm.circuit:
        hit = [bool(broken.intersection(p)) for p in inv.circuits[alarm.circuit].paths]
        return all(hit) if alarm.msgid == "CKT_DOWN" else any(hit)
    return False


def _rank(mine, links):
    return -len(mine), min((a.at for a in mine), default=""), sorted(links)


def correlate(lines, inv: Inventory):
    """lines + inventory -> causes (largest first), each with its tied alternatives, and the alarms no cause explains."""
    alarms = parse(lines, inv)
    heard = {a.link for a in alarms if a.link}
    groups = {}  # broken links -> the things that would break exactly those
    for sid in inv.sections:
        links = frozenset(lid for lid, link in inv.links.items() if sid in link.sections)
        if links & heard:
            groups.setdefault(links, []).append(("cable", sid))
    for lid in sorted(heard):
        groups.setdefault(frozenset([lid]), []).append(("link", lid))

    bit = {}
    for a in alarms:
        if a.link or a.circuit:
            bit.setdefault((a.link, a.circuit, a.msgid if a.circuit else ""), [a, 0])[1] += 1
    kinds = list(bit.values())

    def covered(broken):
        return sum(1 << i for i, (a, _) in enumerate(kinds) if depends(a, broken, inv))

    def weight(mask):
        return sum(n for i, (_, n) in enumerate(kinds) if mask >> i & 1)

    target = weight(covered(set().union(*groups))) if groups else 0
    best_weight, best = 0, []
    for k in range(1, MAX_CAUSES + 1):
        scored = []
        for combo in combinations(groups, k):
            broken = frozenset().union(*combo)
            scored.append((weight(covered(broken)), len(broken - heard), combo))
        if not scored:
            break
        top = max(s[0] for s in scored)
        if top > best_weight:
            silent = min(s[1] for s in scored if s[0] == top)
            best_weight, best = top, [s[2] for s in scored if s[0] == top and s[1] == silent]
        if best_weight >= target:
            break

    chosen = list(best[0]) if best else []
    broken = set().union(*chosen)
    left = [a for a in alarms if a.link or a.circuit]
    causes, pending = [], list(chosen)
    while pending:
        # largest first; equal in size: the one that started first
        links = min(pending, key=lambda g: _rank([a for a in left if depends(a, set(g), inv)], g))
        pending.remove(links)
        mine = [a for a in left if depends(a, set(links), inv)]
        left = [a for a in left if a not in mine]
        things = list(groups[links])
        for other in best[1:]:
            swapped = set(other) - set(chosen)
            if set(chosen) - set(other) == {links} and len(swapped) == 1:
                things += [t for t in groups[swapped.pop()] if t not in things]
        causes.append({"links": set(links), "things": things, "alarms": mine})
    # a line that needs two causes together is explained by them jointly
    joint = [a for a in left if depends(a, broken, inv)]
    if causes:
        causes[0]["alarms"] += joint
    left = [a for a in left if a not in joint]
    for a in left:
        if a.circuit:
            a.why = (
                "by these records nothing that broke is on every path of this line"
                if a.msgid == "CKT_DOWN"
                else "by these records nothing that broke is on this line"
            )
    return {"alarms": alarms, "causes": causes, "unexplained": left + [a for a in alarms if not (a.link or a.circuit)]}


def impact(links: set, inv: Inventory):
    down, spare = [], []
    for c in inv.circuits.values():
        hit = [bool(links.intersection(p)) for p in c.paths]
        if all(hit):
            down.append(c)
        elif any(hit):
            spare.append(c)
    return down, spare
