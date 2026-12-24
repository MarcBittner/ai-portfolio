"""Leave the plant connected, pull the plug, or cut only what the malware can use: works out all three."""

import itertools
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from .fortios import Config, ConfigError, Firewall, ip_range

SPREAD_PORTS = {22: "SSH", 135: "RPC", 139: "NetBIOS", 445: "file sharing", 3389: "remote desktop", 5985: "WinRM",
                5986: "WinRM"}
MAX_POLICIES = 400
SPREAD_RANGE = "22 135 139 445 3389 5985-5986"
Name = Annotated[str, Field(min_length=1, max_length=60)]
Hours = Annotated[float, Field(ge=0, le=1000, allow_inf_nan=False)]
Money = Annotated[float, Field(ge=0, le=10_000_000, allow_inf_nan=False)]


class SheetError(ValueError):
    pass


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, populate_by_name=True)


class System(Strict):
    name: Annotated[str, Field(pattern=r"^[A-Za-z0-9_.-]{1,24}$")]
    ip: str
    zone: Literal["it", "ot"]
    what: Annotated[str, Field(max_length=120)] = ""


class Line(Strict):
    name: Name
    cost_per_hour: Money
    rebuild_hours: Hours = 0
    systems: Annotated[list[str], Field(max_length=40)] = []


class Workaround(Strict):
    do: Annotated[str, Field(min_length=1, max_length=160)]
    minutes: Annotated[float, Field(ge=0, le=6000)]
    lasts: Hours | None = None


class Need(Strict):
    name: Name
    line: Name
    source: str = Field(alias="from")
    to: str
    port: Annotated[str, Field(pattern=r"^(tcp|udp)/\d{1,5}$")]
    survives: Hours
    workaround: Workaround | None = None

    @property
    def proto(self) -> str:
        return self.port.split("/")[0]

    @property
    def number(self) -> int:
        return int(self.port.split("/")[1])

    @property
    def spreads(self) -> bool:
        return self.proto == "tcp" and self.number in SPREAD_PORTS


class Sheet(Strict):
    systems: Annotated[list[System], Field(min_length=1, max_length=40)]
    lines: Annotated[list[Line], Field(min_length=1, max_length=12)]
    needs: Annotated[list[Need], Field(max_length=24)] = []

    @model_validator(mode="after")
    def consistent(self):
        systems, lines = [s.name for s in self.systems], [x.name for x in self.lines]
        for what, names in (("system", systems), ("line", lines), ("need", [n.name for n in self.needs])):
            twice = [n for n in names if names.count(n) > 1]
            if twice:
                raise ValueError(f"{what} {twice[0]!r} is listed twice")
        for s in self.systems:
            ip_range(s.ip)
        for x in self.lines:
            for s in x.systems:
                if s not in systems:
                    raise ValueError(f"line {x.name!r} names system {s!r}, which is not listed")
        for n in self.needs:
            if n.line not in lines:
                raise ValueError(f"need {n.name!r} names line {n.line!r}, which is not listed")
            for s in (n.source, n.to):
                if s not in systems:
                    raise ValueError(f"need {n.name!r} names system {s!r}, which is not listed")
        return self


class Incident(Strict):
    states: dict[str, Literal["suspected", "confirmed"]] = {}
    staff: Annotated[int, Field(ge=0, le=10)] = 2
    clean_hours: Annotated[float, Field(ge=1, le=336)] = 30


def load_sheet(text: str) -> Sheet:
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as e:
        mark = getattr(e, "problem_mark", None)
        where = f"line {mark.line + 1}: " if mark else ""
        raise SheetError(f"Plant sheet, {where}{getattr(e, 'problem', None) or 'this is not YAML'}") from None
    except RecursionError:
        raise SheetError("Plant sheet: nested too deeply") from None
    except ValueError as e:                                  # a date or a number that does not exist
        raise SheetError(f"Plant sheet: {str(e)[:80]}") from None
    if not isinstance(data, dict):
        raise SheetError("Plant sheet: it needs the parts systems, lines and needs")
    try:
        return Sheet.model_validate(data)
    except ValidationError as e:
        first = e.errors()[0]
        where = " ".join(str(x + 1) if isinstance(x, int) else str(x) for x in first["loc"])
        raise SheetError(f"Plant sheet, {where + ': ' if where else ''}{first['msg'].removeprefix('Value error, ')}") \
            from None


def _ranges(sheet: Sheet) -> dict[str, tuple[int, int]]:
    return {s.name: ip_range(s.ip) for s in sheet.systems}


def spread_edges(fw: Firewall, sheet: Sheet) -> list[tuple[str, str, int, int]]:
    """(from, to, policy, port) for every way across the firewall that this kind of malware uses to move."""
    where = _ranges(sheet)
    return [(a.name, b.name, policy, port) for a in sheet.systems for b in sheet.systems
            if a is not b and fw.interface(where[a.name]) != fw.interface(where[b.name])
            for port in SPREAD_PORTS for policy in fw.openings(where[a.name], where[b.name], "tcp", port)]


def _reach(start, segment: dict[str, str], edges) -> dict[str, dict | None]:
    """Everything the malware can get to, each with the step that got it there."""
    found: dict[str, dict | None] = dict.fromkeys(start)
    queue = list(start)
    for here in queue:
        for other, seg in segment.items():
            if other not in found and seg == segment[here]:
                found[other] = {"from": here, "policy": None, "port": None}
                queue.append(other)
        for a, b, policy, port in edges:
            if a == here and b not in found:
                found[b] = {"from": a, "policy": policy, "port": port}
                queue.append(b)
    return found


def _schedule(order, staff: int) -> dict[str, tuple[float, float, int]]:
    free = [0.0] * staff
    out = {}
    for need in order:
        who = free.index(min(free))
        start = free[who]
        free[who] = start + need.workaround.minutes / 60
        out[need.name] = (start, free[who], who + 1)
    return out


def _stopped(sheet: Sheet, incident: Incident) -> set[str]:
    """Lines with a confirmed system of their own. No manual job helps them before the cleaning is done."""
    return {x.name for x in sheet.lines if any(incident.states.get(s) == "confirmed" for s in x.systems)}


def _downtime(sheet: Sheet, lost, times, end: float, stopped) -> dict[str, list[tuple[float, float]]]:
    """For each line the stretches in which at least one lost need has neither run on nor been worked around."""
    out = {}
    for line in sheet.lines:
        gaps = [(0, end)] if line.name in stopped else []
        for need in lost:
            if need.line != line.name:
                continue
            if need.name not in times:
                gaps.append((need.survives, end))
                continue
            begin = max(times[need.name][1], need.survives)
            gaps.append((need.survives, begin))
            if need.workaround.lasts is not None:
                gaps.append((begin + need.workaround.lasts, end))
        merged: list[tuple[float, float]] = []
        for a, b in sorted((a, min(b, end)) for a, b in gaps if a < min(b, end)):
            if merged and a <= merged[-1][1]:
                merged[-1] = (merged[-1][0], max(b, merged[-1][1]))
            else:
                merged.append((a, b))
        out[line.name] = merged
    return out


def _work(sheet: Sheet, lost, incident: Incident):
    """The order of manual work that loses least. All orders are tried up to six jobs, else the first due goes first."""
    rate = {x.name: x.cost_per_hour for x in sheet.lines}
    stopped = _stopped(sheet, incident)
    todo = sorted((n for n in lost if n.workaround and n.line not in stopped), key=lambda n: (n.survives, -rate[n.line]))
    orders = itertools.permutations(todo) if len(todo) <= 6 else [tuple(todo)]
    best = None
    for order in orders if incident.staff else [()]:
        times = _schedule(order, incident.staff)
        down = _downtime(sheet, lost, times, incident.clean_hours, stopped)
        loss = sum(rate[k] * sum(b - a for a, b in v) for k, v in down.items())
        if best is None or loss < best[0] - 1e-6:
            best = (loss, times, down)
    return best


def _still_open(fw: Firewall, sheet: Sheet, reached, segment, where) -> list[dict]:
    """Policies that still lead from a reached system into the clean part of the plant, on ports outside the list."""
    out = []
    for p in fw.policies:
        if not (p["enabled"] and p["accept"]):
            continue
        ports = [f"{proto}/{lo}" if lo == hi else "every other port" if hi - lo > 60000 else f"{proto}/{lo}-{hi}"
                 for proto, lo, hi in p["service"] if hi - lo + 1 > sum(lo <= x <= hi for x in SPREAD_PORTS)
                 or proto == "udp"]
        to = [b.name for b in sheet.systems if b.zone == "ot" and b.name not in reached and any(
            segment[a] != segment[b.name] and _touches(fw, p, segment[a], segment[b.name], where[a], where[b.name])
            for a in reached)]
        if ports and to:
            out.append({"policy": p["id"], "ports": list(dict.fromkeys(ports)), "to": to})
    return out


def _touches(fw, p, seg_a, seg_b, a, b) -> bool:
    if ("any" not in p["srcintf"] and seg_a not in p["srcintf"]) or ("any" not in p["dstintf"] and seg_b not in p["dstintf"]):
        return False
    return p["doubt"] or all(any(x <= hi and lo <= y for x, y in rows) for rows, (lo, hi) in ((p["src"], a), (p["dst"], b)))


def _restore(sheet: Sheet, lost, times, gone, segment, stopped) -> list[dict]:
    """When each lost connection has to be back: the moment the line stops for good without it.

    A confirmed system of a line comes first (need None): its line is down already.
    """
    rate = {x.name: x.cost_per_hour for x in sheet.lines}
    out = [{"system": s, "need": None, "line": x.name, "by": 0, "cost_per_hour": x.cost_per_hour}
           for x in sheet.lines for s in x.systems if s in gone]
    for n in lost:
        if n.line in stopped:
            continue
        by = n.survives
        if n.name in times:
            by = None if n.workaround.lasts is None else max(times[n.name][1], n.survives) + n.workaround.lasts
        ends = [s for s in (n.source, n.to) if s in gone] or [n.source if segment[n.source] != segment[n.to] and next(
            s.zone for s in sheet.systems if s.name == n.source) == "it" else n.to]
        out.append({"system": ends[0], "need": n.name, "line": n.line, "by": by, "cost_per_hour": rate[n.line]})
    return sorted(out, key=lambda x: (x["by"] is None, x["by"] or 0, -x["cost_per_hour"]))


def assess(fw: Firewall, sheet: Sheet, incident: Incident) -> dict:
    """What this firewall means for the plant: who can be reached, what breaks, what it costs."""
    where = _ranges(sheet)
    segment = {k: fw.interface(v) for k, v in where.items()}
    gone = {k for k, v in incident.states.items() if v == "confirmed"}
    reached = _reach(list(incident.states), segment, spread_edges(fw, sheet))
    dirty = {segment[s] for s in incident.states}
    ot = [s.name for s in sheet.systems if s.zone == "ot"]
    plant_reached = [s for s in ot if s in reached and segment[s] not in dirty]
    lost = [n for n in sheet.needs if {n.source, n.to} & gone or (
        segment[n.source] != segment[n.to] and fw.decide(where[n.source], where[n.to], n.proto, n.number)[0] != "accept")]
    loss, times, down = _work(sheet, lost, incident)
    tasks = [{"need": n.name, "line": n.line, "do": n.workaround.do, "start": times[n.name][0], "done": times[n.name][1],
              "due": n.survives, "who": times[n.name][2], "lasts": n.workaround.lasts}
             for n in lost if n.name in times]
    stopped = _stopped(sheet, incident)
    hit = [x for x in sheet.lines if set(x.systems) & set(plant_reached)]
    return {
        "reached": list(reached), "plant_reached": plant_reached, "steps": reached,
        "lost": [n.name for n in lost], "loss": round(loss, 2),
        "tasks": sorted(tasks, key=lambda t: (t["start"], t["who"])),
        "restore": _restore(sheet, lost, times, gone, segment, stopped),
        "still_open": _still_open(fw, sheet, reached, segment, where),
        "helpless": [n.name for n in lost if n.name not in times and n.line not in stopped],
        "stopped": sorted(stopped),
        "lines": [{"line": x.name, "cost_per_hour": x.cost_per_hour, "down": down[x.name],
                   "down_hours": round(sum(b - a for a, b in down[x.name]), 6)} for x in sheet.lines],
        "at_stake": sum(x.cost_per_hour * x.rebuild_hours for x in hit),
        "lines_hit": [{"line": x.name, "rebuild_hours": x.rebuild_hours} for x in hit],
    }


# the change


def _quote(names) -> str:
    return " ".join('"' + str(n).replace("\\", "\\\\").replace('"', '\\"') + '"' for n in names)


def _block(path: str, rows: list[str]) -> str:
    return f"config {path}\n" + "\n".join(rows) + "\nend\n" if rows else ""


def write_change(config: Config, fw: Firewall, sheet: Sheet, cut, keep, confirmed, off=()) -> tuple[str, str]:
    """CLI that puts a deny for the spreading ports in front of each cut policy, and CLI that takes it back.

    A policy in `off` is switched off instead.
    """
    table = config.table("firewall policy")
    new_id = itertools.count(max((int(k) for k in table if k.isdigit()), default=0) + 1)
    where, address = _ranges(sheet), {s.name: s.ip for s in sheet.systems}
    objects, policies, moves, undo, used = [], [], [], [], []

    def policy(name, srcintf, dstintf, src, dst, service, action, before):
        n = next(new_id)
        policies.extend([f"    edit {n}", f"        set name {_quote([name[:35]])}", f"        set srcintf {srcintf}",
                         f"        set dstintf {dstintf}", f"        set srcaddr {src}", f"        set dstaddr {dst}",
                         f"        set action {action}", '        set schedule "always"',
                         f"        set service {service}", "        set logtraffic all", "    next"])
        moves.append(f"    move {n} before {before}")
        undo.append(f"    delete {n}")

    def host(name):
        obj = f"CUT-{name}"
        if name not in used:
            used.append(name)
            lo_hi = address[name]
            if "-" in lo_hi:
                lo, hi = (x.strip() for x in lo_hi.split("-"))
                body = ["        set type iprange", f"        set start-ip {lo}", f"        set end-ip {hi}"]
            else:
                body = [f"        set subnet {lo_hi if '/' in lo_hi else lo_hi + '/32'}"]
            objects.extend([f"    edit {_quote([obj])}", *body, "    next"])
        return _quote([obj])

    first = next(iter(table), None)
    for name in confirmed:
        if first is not None:
            policy(f"CUT {name} out", '"any"', '"any"', host(name), '"all"', '"ALL"', "deny", first)
            policy(f"CUT {name} in", '"any"', '"any"', '"all"', host(name), '"ALL"', "deny", first)
    services = []
    front = [p for p in cut if p not in off]
    for p in front:
        e = table[str(p)]
        sides = _quote(e["srcintf"]), _quote(e["dstintf"])
        for need in keep.get(p, []):
            service = f"KEEP-{need.proto}-{need.number}"
            if service not in services:
                services.append(service)
            policy(f"KEEP {need.name}", _quote([fw.interface(where[need.source])]),
                   _quote([fw.interface(where[need.to])]), host(need.source), host(need.to), _quote([service]), "accept", p)
        policy(f"CUT before {p}", *sides, _quote(e["srcaddr"]), _quote(e["dstaddr"]), '"CUT-SPREAD"', "deny", p)
    disabled, enabled = _switch(config, [p for p in cut if p in off])
    if not policies and not disabled:
        return "", ""
    custom = []
    if front:
        custom += ['    edit "CUT-SPREAD"', f"        set tcp-portrange {SPREAD_RANGE}", "    next"]
    for s in services:
        _, proto, number = s.split("-")
        custom += [f"    edit {_quote([s])}", f"        set {proto}-portrange {number}", "    next"]
    names = (["CUT-SPREAD"] if front else []) + services
    change = (_block("firewall address", objects) + _block("firewall service custom", custom)
              + _block("firewall policy", policies + moves + disabled))
    rollback = (_block("firewall policy", undo + enabled)
                + _block("firewall service custom", [f"    delete {_quote([s])}" for s in names])
                + _block("firewall address", [f"    delete {_quote([f'CUT-{n}'])}" for n in used]))
    return change, rollback


def _switch(config: Config, ids) -> tuple[list[str], list[str]]:
    """Lines that switch policies off, and lines that put each back as it was."""
    off, on = [], []
    for p in ids:
        said = config.table("firewall policy")[str(p)].get("status")
        off += [f"    edit {p}", "        set status disable", "    next"]
        on += [f"    edit {p}", f"        set status {said[0]}" if said else "        unset status", "    next"]
    return off, on


def _unplug(config: Config, fw: Firewall, sheet: Sheet) -> tuple[list[int], str, str]:
    where = _ranges(sheet)
    ot = {fw.interface(where[s.name]) for s in sheet.systems if s.zone == "ot"}
    cut = [p["id"] for p in fw.policies if p["enabled"] and p["accept"] and any(
        "any" in p[side] or p[side] & ot for side in ("srcintf", "dstintf")) and not (
        p["srcintf"] <= ot and p["dstintf"] <= ot)]
    off, on = _switch(config, cut)
    return cut, _block("firewall policy", off), _block("firewall policy", on)


def _smallest(config: Config, fw: Firewall, sheet: Sheet, incident: Incident):
    """Fewest policies cut among the cuts that keep the malware out of the plant at the lowest loss."""
    where = _ranges(sheet)
    segment = {k: fw.interface(v) for k, v in where.items()}
    gone = {k for k, v in incident.states.items() if v == "confirmed"}
    edges = [e for e in spread_edges(fw, sheet) if not {e[0], e[1]} & gone]
    dirty = {segment[s] for s in incident.states}
    protect = {s.name for s in sheet.systems if s.zone == "ot" and segment[s.name] not in dirty}
    start = list(incident.states)
    if not protect & set(_reach(start, segment, edges)):
        return [], {}
    order = [p["id"] for p in fw.policies]
    useful = sorted({e[2] for e in edges}, key=order.index)
    carried = {}
    for n in sheet.needs:
        if n.spreads and segment[n.source] != segment[n.to] and not {n.source, n.to} & gone:
            verdict, policy = fw.decide(where[n.source], where[n.to], n.proto, n.number)
            if verdict == "accept":
                carried[n.name] = (n, policy)

    def left(cut, keep):
        kept = {(n.source, n.to, p, n.number) for n, p in keep}
        return [e for e in edges if e[2] not in cut or e in kept]

    best, safe, losses = None, [], {}
    names = list(carried)[:10]
    for size in range(len(names), -1, -1):
        for chosen in itertools.combinations(names, size):
            # Keeping more needs at no more loss was judged already.
            if any(set(chosen) <= s for s in safe):
                continue
            keep = [carried[n] for n in chosen]
            if protect & set(_reach(start, segment, left(set(useful), keep))):
                continue
            safe.append(set(chosen))
            for cut in _fewest(useful, lambda c, k=keep: _reach(start, segment, left(set(c), k)), protect):
                stay = {n.name for n, p in keep}
                lost = [n for n in sheet.needs if {n.source, n.to} & gone or (
                    n.name in carried and carried[n.name][1] in cut and n.name not in stay)]
                names_lost = tuple(n.name for n in lost)
                if names_lost not in losses:
                    losses[names_lost] = _work(sheet, lost, incident)[0]
                loss = losses[names_lost]
                reach = len(_reach(start, segment, left(set(cut), keep)))
                key = (round(loss, 2), len(lost), len(cut), reach, [order.index(p) for p in cut])
                if best is None or key < best[0]:
                    by_policy = {}
                    for n, p in keep:
                        if p in cut:
                            by_policy.setdefault(p, []).append(n)
                    best = (key, list(cut), by_policy)
    return best[1], best[2]


def _unused(fw: Firewall, sheet: Sheet, cut) -> list[int]:
    """Cut policies that lead from IT into the plant and carry nothing the plant sheet asks for."""
    where = _ranges(sheet)
    ot = {fw.interface(where[s.name]) for s in sheet.systems if s.zone == "ot"}
    needed = {x for n in sheet.needs for x in fw.openings(where[n.source], where[n.to], n.proto, n.number)}
    return [p["id"] for p in fw.policies if p["id"] in cut and p["id"] not in needed and p["dstintf"] <= ot
            and not p["srcintf"] & ot]


def _closes(fw: Firewall, cut) -> list[dict]:
    """Between which networks the spreading ports close, for the policies that stay on behind a deny."""
    return [{"policy": p["id"], "from": sorted(p["srcintf"]), "to": sorted(p["dstintf"])}
            for p in fw.policies if p["id"] in cut]


def _fewest(useful, reach, protect):
    """All cuts of the smallest size that works. With many policies: drop one after the other while it stays safe."""
    if len(useful) <= 12:
        must = [p for p in useful if protect & set(reach([x for x in useful if x != p]))]
        rest = [p for p in useful if p not in must]
        for size in range(len(rest) + 1):
            hits = [c for c in (sorted((*must, *x), key=useful.index) for x in itertools.combinations(rest, size))
                    if not protect & set(reach(c))]
            if hits:
                return hits
    cut = list(useful)
    for p in reversed(useful):
        rest = [x for x in cut if x != p]
        if not protect & set(reach(rest)):
            cut = rest
    return [tuple(cut)]


def path_to(result: dict, target: str) -> list[dict]:
    out, here = [], target
    while here and result["steps"].get(here):
        step = result["steps"][here]
        out.insert(0, {"from": step["from"], "to": here, "policy": step["policy"], "port": step["port"]})
        here = step["from"]
    return out


def answer(config_text: str, sheet: Sheet, incident: Incident) -> dict:
    config = Config().run(config_text)
    fw = Firewall(config)
    if not fw.policies:
        raise ConfigError("the config has no firewall policy")
    if len(fw.policies) > MAX_POLICIES:
        raise ConfigError(f"{len(fw.policies)} policies; this page takes {MAX_POLICIES}")
    where = _ranges(sheet)
    segment = {k: fw.interface(v) for k, v in where.items()}
    for s in sheet.systems:
        if segment[s.name] is None:
            raise SheetError(f"Plant sheet: {s.name} at {s.ip} is in no interface network of the firewall")
    for s in incident.states:
        if s not in where:
            raise SheetError(f"{s!r} is not in the plant sheet")
    warnings = list(fw.warnings)
    for n in sheet.needs:
        if segment[n.source] == segment[n.to]:
            continue
        verdict, policy = fw.decide(where[n.source], where[n.to], n.proto, n.number)
        if verdict != "accept":
            by = f"policy {policy}" if policy is not None else "no policy allows it"
            warnings.append(f"{n.name}: {n.source} to {n.to} on {n.port} is {'not proven' if verdict == 'unclear' else 'blocked'}"
                            f" today ({by}). Check the sheet or the config.")
    confirmed = [k for k, v in incident.states.items() if v == "confirmed"]
    cut, keep = _smallest(config, fw, sheet, incident)
    unused = _unused(fw, sheet, cut)
    small = write_change(config, fw, sheet, cut, keep, confirmed, unused)
    out, *off = _unplug(config, fw, sheet)
    policy_names = {p["id"]: p["name"] for p in fw.policies}
    options = []
    for key, ids, (change, rollback), kept in (
            ("leave", [], ("", ""), []), ("unplug", out, off, []),
            ("smallest", cut, small, [n.name for rows in keep.values() for n in rows])):
        # Judged from the config after the change has run, not from the plan that wrote it.
        changed = Config().run(config_text)
        if change:
            changed.run(change)
        result = assess(Firewall(changed), sheet, incident)
        plant = result["plant_reached"]
        result["paths"] = {s: path_to(result, s) for s in result["reached"] if result["steps"][s]}
        result["entry"] = min((path_to(result, s) for s in plant), key=len, default=[])
        del result["steps"]
        options.append({"key": key, "cut": ids, "kept": kept, "switched_off": unused if key == "smallest" else ids,
                        "closes": _closes(fw, set(ids) - set(unused)) if key == "smallest" else [],
                        "change": change, "rollback": rollback, **result})
    if options[2]["plant_reached"]:
        raise ConfigError("No cut on this firewall keeps the malware out of the plant.")
    dirty = sorted({segment[s] for s in incident.states})
    ot = {segment[s.name] for s in sheet.systems if s.zone == "ot"}
    return {"options": options, "warnings": warnings, "policies": policy_names, "segments": segment,
            "already_inside": [d for d in dirty if d in ot], "ports": {str(k): v for k, v in SPREAD_PORTS.items()}}
