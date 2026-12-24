"""Groups a night's stopped integrations by cause, finds the layer where one edit is enough, proves it, releases it."""

import hashlib
import json
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from functools import lru_cache

from . import config, engine, world
from .config import FIELDS, LAYERS, ConfigError, merge
from .ledger import Ledger

DATE_FORMATS = ("MM/DD/YYYY", "DD/MM/YYYY", "YYYY-MM-DD", "YYYYMMDD", "DD-MM-YYYY", "MM-DD-YYYY", "DD.MM.YYYY")
FIELD_KINDS = {"missing_column", "bad_date", "moved_dates", "unknown_code", "bad_amount"}
WORDS = {"member_id": "member number", "plan": "plan", "tier": "coverage tier", "effective_date": "start date",
         "end_date": "end date", "premium": "premium"}


class DeskError(ValueError):
    pass


def resolve(layers: dict, source: str, override: dict) -> dict:
    _, family, _, own = world.SOURCES[source]
    return merge(
        world.PLATFORM, layers.get(("platform", "platform"), {}),
        world.FAMILIES[family][1], layers.get(("family", family), {}),
        own, layers.get(("source", source), {}),
        override,
    )


def version(cfg: dict) -> str:
    return hashlib.sha256(json.dumps(cfg, sort_keys=True).encode()).hexdigest()[:12]


@lru_cache(maxsize=1)
def the_world() -> world.World:
    return world.build(lambda source, override: resolve({}, source, override))


@dataclass
class Load:
    integration: str
    file: str
    day: str
    mode: str
    version: str
    rows: dict


@dataclass
class State:
    layers: dict = field(default_factory=dict)
    overrides: dict[str, dict] = field(default_factory=dict)
    outcomes: dict[str, list[engine.Result]] = field(default_factory=dict)
    loads: dict[str, list[Load]] = field(default_factory=dict)
    asked: set[str] = field(default_factory=set)
    receipts: list[dict] = field(default_factory=list)

    def cfg(self, iid: str) -> dict:
        return resolve(self.layers, world_of(iid).source, self.overrides.get(iid, {}))


def world_of(iid: str) -> world.Integration:
    return the_world().integrations[iid]


def loads_of(iid: str, cfg: dict, results: list[engine.Result]) -> list[Load]:
    v = version(cfg)
    files = world_of(iid).files
    return [Load(iid, f.name, f.day, cfg["mode"], v, r.rows) for f, r in zip(files, results, strict=False) if r.status == "ok"]


def stopped(results: list[engine.Result]) -> bool:
    return results[-1].status != "ok"


@lru_cache(maxsize=1)
def tonight() -> State:
    s = State(overrides={i.id: i.override for i in the_world().integrations.values() if i.override})
    for iid, it in the_world().integrations.items():
        cfg = s.cfg(iid)
        s.outcomes[iid] = engine.run(cfg, it.files, it.known)
        s.loads[iid] = loads_of(iid, cfg, s.outcomes[iid])
    return s


# ---- causes

@dataclass
class Cause:
    id: str
    layer: str
    target: str
    field: str | None
    kinds: Counter
    integrations: list[str]


def causes(state: State) -> list[Cause]:
    """Same source and same field is one cause. Sources that share an export system and break alike are one cause too."""
    by_source: dict[tuple[str, str], list[str]] = defaultdict(list)
    out = []
    for iid, results in state.outcomes.items():
        p = results[-1].problem
        if not p:
            continue
        if p.kind in FIELD_KINDS:
            by_source[(world_of(iid).source, p.field)].append(iid)
        else:
            out.append(Cause(f"integration:{iid}", "client", iid, None, Counter([p.kind]), [iid]))
    by_family = defaultdict(list)
    for source, fieldname in by_source:
        by_family[(world.SOURCES[source][1], fieldname)].append(source)
    for (family, fieldname), sources in by_family.items():
        for layer, target, members in ([("family", family, sources)] if len(sources) > 1 else [("source", sources[0], sources)]):
            ids = [i for s in members for i in by_source[(s, fieldname)]]
            kinds = Counter(state.outcomes[i][-1].problem.kind for i in ids)
            out.append(Cause(f"{layer}:{target}:{fieldname}", layer, target, fieldname, kinds, ids))
    return sorted(out, key=lambda c: (-len(c.integrations), c.id))


def scope(layer: str, target: str) -> list[str]:
    every = the_world().integrations
    if layer == "platform":
        return list(every)
    return [i for i, it in every.items() if getattr(it, layer) == target]


def layer_name(layer: str, target: str) -> str:
    if layer == "platform":
        return "Platform defaults"
    if layer == "family":
        return world.FAMILIES[target][0]
    if layer == "source":
        return world.SOURCES[target][0]
    it = world_of(target)
    return f"{it.client} / {world.SOURCES[it.source][0]}"


def headline(c: Cause) -> str:
    if c.field == "effective_date":
        return "Start dates arrive in a different order or format"
    if "missing_column" in c.kinds:
        return f"The {WORDS[c.field]} column is no longer in the file"
    if "unknown_code" in c.kinds:
        return "A coverage tier code nobody has mapped"
    if c.field:
        return f"The {WORDS[c.field]} cannot be read"
    return {
        "trailer": "The file was cut short",
        "missing_members": "Covered people are missing from a full file",
    }.get(next(iter(c.kinds)), "The file cannot be read")


def waiting_members(ids: list[str], state: State) -> int:
    return sum(len({r[0] for f in world_of(i).files for _, r in engine.split(state.cfg(i), f.text)[1] if r}) for i in ids)


def cause_card(c: Cause, state: State) -> dict:
    where = scope(c.layer, c.target) if c.field else c.integrations
    return {
        "id": c.id, "headline": headline(c), "where": layer_name(c.layer, c.target), "layer": c.layer,
        "stopped": len(c.integrations), "of": len(where), "members": waiting_members(c.integrations, state),
        "unreadable": sum(state.outcomes[i][-1].status == "failed" for i in c.integrations),
        "held": sum(state.outcomes[i][-1].status == "held" for i in c.integrations),
        "config": bool(c.field), "asked": c.id in state.asked,
    }


def night(state: State) -> dict:
    found = causes(state)
    bad = sum(stopped(r) for r in state.outcomes.values())
    return {
        "night": world.NIGHT, "integrations": len(state.outcomes), "sources": len(world.SOURCES),
        "clients": len({i.client for i in the_world().integrations.values()}),
        "stopped": bad, "loaded": len(state.outcomes) - bad,
        "overrides": len(state.overrides), "sources_view": sources_view(state), "causes": [cause_card(c, state) for c in found], "releases": state.receipts,
    }


def sources_view(state: State) -> list[dict]:
    total, bad = Counter(), Counter()
    for iid, results in state.outcomes.items():
        total[world_of(iid).source] += 1
        bad[world_of(iid).source] += stopped(results)
    rows = [{"name": n, "system": world.FAMILIES[f][0], "total": total[s], "stopped": bad[s]}
            for s, (n, f, _, _) in world.SOURCES.items()]
    return sorted(rows, key=lambda r: (r["system"], r["name"]))


def find(state: State, cause_id: str) -> Cause:
    for c in causes(state):
        if c.id == cause_id:
            return c
    raise DeskError("This cause is not open any more. Go back to the night's list")


# ---- the edit the evidence points to

def known_pairs(state: State, c: Cause):
    """Every waiting record of the cause as (header, cells, last accepted row or None, configuration)."""
    for iid in c.integrations:
        it, cfg = world_of(iid), state.cfg(iid)
        for f in it.files:
            header, records, _ = engine.split(cfg, f.text)
            key = accepted_header(cfg, header, "member_id")
            for _, cells in records:
                if key is not None and len(cells) == len(header):
                    yield header, cells, it.known.get(cells[key]), cfg


def accepted_header(cfg: dict, header: list[str], name: str) -> int | None:
    try:
        return engine.columns({**cfg, "columns": {f: cfg["columns"][name] for f in FIELDS}}, header)[name]
    except engine.Bad:
        return None


def suggest(state: State, c: Cause) -> dict:
    if c.field == "effective_date":
        return suggest_date(state, c)
    if "missing_column" in c.kinds:
        return suggest_column(state, c)
    if "unknown_code" in c.kinds:
        return suggest_code(state, c)
    return {"patch": None, "why": "No edit suggested. Read the sample lines and write one.", "evidence": None}


def suggest_date(state: State, c: Cause) -> dict:
    values = []
    for header, cells, was, cfg in known_pairs(state, c):
        at = accepted_header(cfg, header, "effective_date")
        if at is not None:
            values.append((cells[at], was.effective_date if was else None))
    known = [v for v in values if v[1]]
    table = []
    for fmt in DATE_FORMATS:
        read = [(try_date(raw, fmt), was) for raw, was in values]
        table.append({"option": fmt, "readable": sum(r is not None for r, _ in read),
                      "agree": sum(r is not None and r == was for r, was in read if was)})
    table.sort(key=lambda t: (-t["agree"], -t["readable"]))
    best = table[0]
    sure = values and best["readable"] == len(values) and best["agree"] >= 0.9 * len(known) and known
    return {
        "patch": {"date_format": best["option"]} if sure else None,
        "why": f"Read as {best['option']}, {best['agree']:,} of {len(known):,} known members keep the start date already on file."
        if sure else "No single format reads every waiting date and keeps the dates on file.",
        "evidence": {"title": "Each format tried on every waiting start date", "column": "Date format",
                     "total": len(values), "known": len(known), "rows": [t for t in table if t["readable"]]},
    }


def try_date(raw: str, fmt: str) -> str | None:
    try:
        return engine.read_date(raw, fmt, "effective_date")
    except engine.Bad:
        return None


def suggest_column(state: State, c: Cause) -> dict:
    agree, seen, total, known, old = Counter(), Counter(), 0, 0, None
    for header, cells, was, cfg in known_pairs(state, c):
        used = {h for v in cfg["columns"].values() for h in ([v] if isinstance(v, str) else v)}
        old = cfg["columns"][c.field]
        total += 1
        known += was is not None
        for h, value in zip(header, cells, strict=True):
            if h not in used:
                seen[h] += 1
                agree[h] += was is not None and reads_as(cfg, c.field, value) == getattr(was, c.field)
    table = sorted(({"option": h, "readable": n, "agree": agree[h]} for h, n in seen.items()), key=lambda t: -t["agree"])
    sure = bool(table) and known and table[0]["readable"] == total and table[0]["agree"] >= 0.9 * known
    old_names = [old] if isinstance(old, str) else list(old or [])
    return {
        "patch": {"columns": {c.field: [*old_names, table[0]["option"]]}} if sure else None,
        "why": f"Column {table[0]['option']} gives {table[0]['agree']:,} of {known:,} known members the {WORDS[c.field]} already "
        "on file. Accepting both names keeps clients on the older export working." if sure
        else "No unused column agrees with the values on file.",
        "evidence": {"title": f"Unused columns compared with the {WORDS[c.field]} on file", "column": "Column",
                     "total": total, "known": known, "rows": table},
    }


def reads_as(cfg: dict, name: str, value: str):
    try:
        if name == "tier":
            return cfg["tiers"].get(value)
        if name in ("effective_date", "end_date"):
            return engine.read_date(value, cfg["date_format"], name) if value else None
        return engine.read_premium(value) if name == "premium" else value
    except engine.Bad:
        return None


def suggest_code(state: State, c: Cause) -> dict:
    codes: Counter = Counter()
    before: Counter = Counter()
    for header, cells, was, cfg in known_pairs(state, c):
        at = accepted_header(cfg, header, "tier")
        if at is not None and cells[at] not in cfg["tiers"]:
            codes[cells[at]] += 1
            before[was.tier if was else "new"] += 1
    names = [k for k, _ in codes.most_common(5)]
    choices = [{"tier": t, "before": before[t], "patch": config.to_yaml({"tiers": dict.fromkeys(names, t)})} for t in config.TIERS]
    return {
        "patch": None,
        "why": f"{sum(codes.values())} people carry the code {', '.join(names)}. {before['new']} of them are new. "
        "What a code means is a benefits decision, so nothing is suggested. Choose the meaning.",
        "evidence": None, "choices": sorted(choices, key=lambda x: -x["before"]),
    }


# ---- proof

@dataclass
class Change:
    integration: str
    verdict: str
    action: str | None
    old: list[engine.Result]
    new: list[engine.Result]
    cfg: dict
    override: dict
    old_cfg: dict


@dataclass
class Proof:
    changes: list[Change]
    in_scope: int
    weakened: list[str]
    blockers: list[str]
    settle: int  # pins and clears that would make the edit safe

    def count(self, verdict: str) -> int:
        return sum(c.verdict == verdict for c in self.changes)


def judge(it: world.Integration, old: list, new: list) -> str:
    was_ok, is_ok = not stopped(old), not stopped(new)
    if not is_ok:
        return "broken" if was_ok else "stopped"
    if not was_ok:
        return "recovered"
    if [r.rows for r in old] == [r.rows for r in new]:
        return "same"
    a, b = (sum(engine.distance(r.rows, it.known) for r in rs) for rs in (old, new))
    return "repaired" if b < a else "changed"


def without(override: dict, paths: list[tuple[str, ...]]) -> dict:
    out = {k: dict(v) if isinstance(v, dict) else v for k, v in override.items()}
    for path in paths:
        if len(path) == 2 and isinstance(out.get(path[0]), dict):
            out[path[0]].pop(path[1], None)
        elif len(path) == 1:
            out.pop(path[0], None)
    return {k: v for k, v in out.items() if v != {}}


def prove(state: State, layer: str, target, patch: dict, settle: bool) -> Proof:
    """Runs the edit on every integration that inherits it. `target` is a list of integrations for the client layer."""
    ids = target if layer == "client" else scope(layer, target)
    paths = config.leaves(patch)
    layers = state.layers if layer == "client" else {
        **state.layers, (layer, target): merge(state.layers.get((layer, target), {}), patch)}
    changes, weak, fixable = [], set(), 0
    for iid in ids:
        it, old_cfg, old = world_of(iid), state.cfg(iid), state.outcomes[iid]
        override = state.overrides.get(iid, {})
        new_override = merge(override, patch) if layer == "client" else override
        cfg = resolve(layers, it.source, new_override)
        if cfg["format"] != old_cfg["format"]:
            check_format(cfg)
        new = old if cfg == old_cfg else engine.run(cfg, it.files, it.known)
        verdict = judge(it, old, new) if cfg != old_cfg else "untouched"
        action = None
        if verdict in ("broken", "changed") and layer != "client":
            fixable += 1
            if settle:
                new_override = merge(override, config.only(old_cfg, paths))
                action, cfg = "pin", resolve(layers, it.source, new_override)
                new = engine.run(cfg, it.files, it.known)
                verdict = judge(it, old, new)
        elif stopped(new) and layer != "client" and (cleared := without(override, paths)) != override:
            open_cfg = resolve(layers, it.source, cleared)
            retry = engine.run(open_cfg, it.files, it.known)
            if judge(it, old, retry) == "recovered":
                fixable += 1
                verdict = "hidden"
                if settle:
                    verdict, action, cfg, new, new_override = "recovered", "clear", open_cfg, retry, cleared
        weak.update(config.weakened(old_cfg, cfg))
        changes.append(Change(iid, verdict, action, old, new, cfg, new_override, old_cfg))
    proof = Proof(changes, len(ids), sorted(weak), [], fixable)
    proof.blockers = blockers(proof)
    return proof


def check_format(cfg: dict) -> None:
    if cfg["format"] == "fixed" and not set(FIELDS) <= set(cfg.get("positions", {})):
        raise ConfigError("format: fixed also needs positions for every field")


def differences(p: Proof) -> tuple[Counter, int]:
    """Per field, how many values about to be loaded differ from the last accepted ones, and out of how many known rows."""
    differs, total = Counter(), 0
    for c in p.changes:
        if c.verdict not in ("recovered", "repaired"):
            continue
        known = world_of(c.integration).known
        for r in c.new:
            for m in r.rows.keys() & known.keys():
                total += 1
                differs.update(f for f in FIELDS[1:] if getattr(r.rows[m], f) != getattr(known[m], f))
    return differs, total


def blockers(p: Proof) -> list[str]:
    out = []
    if p.weakened:
        out.append(f"It loosens a safety check ({', '.join(p.weakened)}). A file that looks wrong must be asked about, not let in.")
    if n := p.count("broken"):
        out.append(f"{n} integrations that loaded last night would stop." if n > 1 else "1 integration that loaded last night would stop.")
    if n := p.count("changed"):
        out.append(f"{n} integration{'s' if n > 1 else ''} would load different values, no closer to what is on file.")
    differs, total = differences(p)
    limit = world.PLATFORM["checks"]["max_moved_share"]
    for f in FIELDS[1:]:
        if differs[f] > limit * total:
            out.append(f"{differs[f]:,} of {total:,} rows of known people would get a different {WORDS[f]} than the one on file. "
                       f"More than {limit:.0%} looks like a wrong setting.")
    if not p.count("recovered") + p.count("repaired"):
        out.append("It helps no integration.")
    return out


def proof_view(p: Proof) -> dict:
    order = ("broken", "changed", "hidden", "stopped", "repaired", "recovered", "same")
    listed = [c for c in p.changes if c.verdict in order]
    listed.sort(key=lambda c: (c.action is None, order.index(c.verdict), c.integration))
    blind = [c for c in listed if c.verdict == "same" and c.action is None and same_either_way(c)]
    differs, compared = differences(p)
    return {
        "in_scope": p.in_scope, "blockers": p.blockers, "may_release": not p.blockers, "to_settle": p.settle,
        "pinned": sum(c.action == "pin" for c in p.changes), "cleared": sum(c.action == "clear" for c in p.changes),
        "counts": {v: p.count(v) for v in (*order, "untouched")},
        "blind": [layer_name("client", c.integration) for c in blind],
        "differs": [{"field": WORDS[f], "count": differs[f]} for f in FIELDS[1:] if differs[f]],
        "compared": compared,
        "rows": [row_view(c) for c in listed],
    }


def same_either_way(c: Change) -> bool:
    """The old date format is gone, yet the rows are equal: this file cannot show which format the client sends."""
    old, new = (([f] if isinstance(f, str) else f) for f in (c.old_cfg["date_format"], c.cfg["date_format"]))
    return not set(old) & set(new)


def row_view(c: Change) -> dict:
    it = world_of(c.integration)
    out = {"client": it.client, "source": world.SOURCES[it.source][0], "verdict": c.verdict, "action": c.action,
           "problem": None, "example": None}
    bad = c.new[-1].problem
    if bad:
        out["problem"] = bad.message
    for old, new in zip(c.old, c.new, strict=False):
        for m, row in new.rows.items():
            if c.verdict in ("changed", "repaired", "broken") and m in old.rows and old.rows[m] != row:
                f = next(f for f in FIELDS[1:] if getattr(old.rows[m], f) != getattr(row, f))
                was = getattr(it.known.get(m), f, None)
                out["example"] = {"member": m, "field": WORDS[f], "on_file": was, "now": getattr(old.rows[m], f),
                                  "with_edit": getattr(row, f)}
                return out
    return out


def options(state: State, c: Cause, patch: dict) -> list[dict]:
    """The same edit written at each layer, with the pins and clears it would need."""
    it = world_of(c.integrations[0])
    sources = sorted({world_of(i).source for i in c.integrations})
    plans = [("client", [c.integrations])]
    plans.append(("source", sources))
    plans += [("family", [it.family]), ("platform", ["platform"])]
    out, group = [], set(c.integrations)
    for layer, targets in plans:
        proofs = [prove(state, layer, t, patch, True) for t in targets]
        changes = [x for p in proofs for x in p.changes]
        fixed = sum(x.verdict == "recovered" and x.integration in group for x in changes)
        pins, clears = (sum(x.action == a for x in changes) for a in ("pin", "clear"))
        out.append({
            "layer": layer, "target": targets[0] if layer != "client" and len(targets) == 1 else None,
            "name": f"{len(group)} client overrides" if layer == "client" else
            " + ".join(layer_name(layer, t) for t in targets),
            "edits": len(group) if layer == "client" else len(targets), "pins": pins, "clears": clears,
            "recovered": fixed, "repaired": sum(x.verdict == "repaired" for x in changes),
            "reach": sum(p.in_scope for p in proofs), "left": len(group) - fixed,
        })
    for o in out:
        o["changes"] = o["edits"] + o["pins"] + o["clears"]
    best = min(out, key=lambda o: (o["left"], -o["repaired"], o["changes"], LAYERS[::-1].index(o["layer"])))
    for o in out:
        o["best"] = o is best and o["left"] < len(group)
    return out


def settings(state: State, c: Cause, patch: dict) -> list[dict]:
    """Where each edited setting gets its value today."""
    it = world_of(c.integrations[0])
    out = []
    for path in config.leaves(patch):
        stack = [
            ("platform", "Platform defaults", [world.PLATFORM, state.layers.get(("platform", "platform"), {})]),
            ("family", layer_name("family", it.family),
             [world.FAMILIES[it.family][1], state.layers.get(("family", it.family), {})]),
        ]
        for s in sorted({world_of(i).source for i in c.integrations}):
            stack.append(("source", layer_name("source", s), [world.SOURCES[s][3], state.layers.get(("source", s), {})]))
        rows = [{"layer": la, "name": n, "value": show(config.lookup(merge(*parts), path))} for la, n, parts in stack]
        own = Counter(show(v) for i in scope("family", it.family) if world_of(i).source in {world_of(x).source for x in c.integrations}
                      and (v := config.lookup(state.overrides.get(i, {}), path)) is not None)
        for v, n in own.items():
            rows.append({"layer": "client", "name": f"{n} client override{'s' if n > 1 else ''}", "value": v})
        out.append({"setting": ".".join(path), "rows": rows})
    return out


def show(value) -> str | None:
    return " or ".join(value) if isinstance(value, list) else None if value is None else str(value)


def samples(state: State, c: Cause) -> list[dict]:
    out, kinds = [], set()
    for iid in sorted(c.integrations, key=lambda i: state.outcomes[i][-1].problem.kind):
        p = state.outcomes[iid][-1].problem
        if p.kind in kinds and len(out) >= 3 or sum(s["kind"] == p.kind for s in out) >= 2:
            continue
        kinds.add(p.kind)
        out.append({"kind": p.kind, "status": state.outcomes[iid][-1].status, "who": layer_name("client", iid),
                    "message": p.message, "line": p.line, "raw": p.raw})
    return out[:4]


def cause_view(state: State, cause_id: str, patch_text: str | None) -> dict:
    c = find(state, cause_id)
    out = {**cause_card(c, state), "samples": samples(state, c), "suggestion": None, "options": [], "settings": [],
           "patch": None, "letter": None}
    if not c.field:
        out["letter"] = letter(c, state)
        return out
    s = suggest(state, c)
    patch = config.parse_patch(patch_text) if patch_text else s["patch"]
    out["suggestion"] = {k: v for k, v in s.items() if k != "patch"}
    if patch:
        out["patch"] = patch_text or config.to_yaml(patch)
        out["options"] = options(state, c, patch)
        out["settings"] = settings(state, c, patch)
    return out


def letter(c: Cause, state: State) -> str:
    it = world_of(c.target)
    p = state.outcomes[c.target][-1].problem
    f = it.files[-1]
    ask = ("Please send the complete file again." if p.kind == "trailer" else
           "Please confirm whether these people really left, or send the complete file again.")
    return (f"To: {world.SOURCES[it.source][0]}, file support\nSubject: {f.name} for {it.client}\n\n"
            f"We received {f.name} on {f.day} and did not load it. {p.message}. {ask}\n"
            "Coverage stays as it was in the last accepted file until we hear from you.")


# ---- release and replay

def target_of(state: State, layer: str, target: str | None, cause_id: str):
    if layer == "client":
        return find(state, cause_id).integrations
    if layer == "platform":
        return "platform"
    known = world.FAMILIES if layer == "family" else world.SOURCES
    if target not in known:
        raise DeskError("Choose where to write the edit")
    return target


def release(state: State, item: dict) -> State:
    layer, patch = item["layer"], config.parse_patch(item["patch"])
    target = target_of(state, layer, item.get("target"), item["cause"])
    c = find(state, item["cause"])
    p = prove(state, layer, target, patch, item["settle"])
    if p.blockers:
        raise DeskError("Not released. " + " ".join(p.blockers))
    new = State(dict(state.layers), dict(state.overrides), dict(state.outcomes), dict(state.loads), set(state.asked), [])
    if layer != "client":
        new.layers[(layer, target)] = merge(state.layers.get((layer, target), {}), patch)
    todo = []
    for ch in p.changes:
        if ch.override:
            new.overrides[ch.integration] = ch.override
        else:
            new.overrides.pop(ch.integration, None)
        new.outcomes[ch.integration] = ch.new
        if ch.verdict in ("recovered", "repaired"):
            fresh = loads_of(ch.integration, ch.cfg, ch.new)
            new.loads[ch.integration] = [*state.loads[ch.integration], *fresh]
            todo += fresh
    receipt = {
        "headline": headline(c), "where": f"{len(target)} client overrides" if layer == "client" else layer_name(layer, target),
        "layer": layer, "patch": item["patch"], "recovered": p.count("recovered"), "repaired": p.count("repaired"),
        "pinned": sum(x.action == "pin" for x in p.changes), "cleared": sum(x.action == "clear" for x in p.changes),
        **replay(state, todo),
    }
    new.receipts = [*state.receipts, receipt]
    return new


def replay(before: State, todo: list[Load], times: int = 1) -> dict:
    """Loads files oldest first into the coverage table as it stood before the release."""
    ledger = ledger_for(before, sorted({x.integration for x in todo}))
    try:
        for _ in range(times):
            done = [ledger.load(x.integration, x.file, x.day, x.mode, x.version, x.rows)
                    for x in sorted(todo, key=lambda x: (x.day, x.integration))]
    finally:
        ledger.close()
    return {"files": len(todo), "already": sum(d["already"] for d in done), "written": sum(d["written"] for d in done),
            "kept_newer": sum(d["kept_newer"] for d in done)}


def ledger_for(state: State, ids: list[str]) -> Ledger:
    ledger = Ledger()
    for iid in ids:
        it = world_of(iid)
        ledger.seed(iid, it.known, it.as_of)
        for x in state.loads[iid]:
            ledger.load(iid, x.file, x.day, x.mode, x.version, x.rows)
    return ledger


def step(state: State, item: dict) -> State:
    if item["type"] == "release":
        return release(state, item)
    c = find(state, item["cause"])
    if c.field:
        raise DeskError("This cause is a configuration matter, there is nothing to ask the source")
    return State(state.layers, state.overrides, state.outcomes, state.loads, {*state.asked, c.id}, state.receipts)


@lru_cache(maxsize=64)
def _after(log: str) -> State:
    items = json.loads(log)
    if not items:
        return tonight()
    return step(_after(json.dumps(items[:-1], sort_keys=True)), items[-1])


def after(log: list[dict]) -> State:
    """The whole desk is a function of the visitor's own log, so the server keeps nothing about a visitor."""
    return _after(json.dumps(log, sort_keys=True))


def replay_again(log: list[dict], index: int) -> dict:
    if not (0 <= index < len(log)) or log[index]["type"] != "release":
        raise DeskError("There is no such release")
    before, done = after(log[:index]), after(log[: index + 1])
    todo = [x for iid, loads in done.loads.items() for x in loads[len(before.loads[iid]) :]]
    return replay(before, todo, times=2)


# ---- a visitor's own file

def try_file(state: State, source: str, patch_text: str, text: str) -> dict:
    if source not in world.SOURCES:
        raise DeskError("Choose a source")
    override = config.parse_patch(patch_text) if patch_text.strip() else {}
    cfg = resolve(state.layers, source, override)
    check_format(cfg)
    r = engine.read(cfg, engine.File("pasted", world.NIGHT, text))
    p = r.problem
    return {
        "status": r.status, "config": config.to_yaml(cfg), "read": len(r.rows),
        "problem": p and {"message": p.message, "line": p.line, "raw": p.raw, "count": p.count},
        "rows": [{"member_id": m, **vars(row)} for m, row in list(r.rows.items())[:200]],
    }
