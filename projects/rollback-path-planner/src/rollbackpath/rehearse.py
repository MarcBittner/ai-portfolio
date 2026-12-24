"""Walks a list of steps through a model of production and says what breaks after each one.

A step that would be refused is reported and then carried out as if forced, so one run shows every problem.
"""
from dataclasses import dataclass, field

from .bundle import Query, Release, Service, plain_route
from .queries import check, writes
from .schema import Change, Schema
from .sqltext import NotRead, SqlError, literal, statements


@dataclass
class State:
    schema: Schema
    running: dict[str, set[str]]
    flags: dict[str, bool]
    autosync: bool
    hook_history_ok: bool = False
    restored: set[str] = field(default_factory=set)
    rebuilt: set[str] = field(default_factory=set)
    registered: set[str] = field(default_factory=set)
    old_seen: set[str] = field(default_factory=set)


def problem(layer: str, text: str, level: str = "broken", **more) -> dict:
    return {"layer": layer, "text": text, "level": level, "code": 0, "service": "", "release": "", "where": "",
            "sql": "", "line": 0} | more


def _hit(q: Query, release: str, level: str, text: str, code: int = 0) -> dict:
    return problem("Database", text, level, code=code, service=q.service, release=release, where=q.where,
                   sql=q.statement.text, line=q.statement.line)


def statement_problems(r: Release, q: Query, version: str, schema: Schema) -> list[dict]:
    key = (version, q.statement.line, schema.stamp)
    if key not in r.remembered:
        r.remembered[key] = _statement_problems(r, q, version, schema)
    return r.remembered[key]


def _statement_problems(r: Release, q: Query, version: str, schema: Schema) -> list[dict]:
    try:
        found = check(q.statement, schema, r.settings["strict_sql"])
    except NotRead as e:
        return [_hit(q, version, "look", f"Not checked: {e}")]
    out = []
    for p in found:
        if p.level == "silent":
            out.append(_hit(q, version, "look", f"{p.message}: without strict mode this is stored without an error, "
                                                f"with an empty or cut value in {p.column}", p.code))
        else:
            out.append(_hit(q, version, "broken", p.message, p.code))
    return out


def standing(r: Release, state: State) -> list[dict]:
    """Everything that fails while production stays as it is now."""
    out = []
    for version, queries in (("current", r.current), ("previous", r.previous)):
        for q in queries:
            if version in state.running.get(q.service, ()) and state.flags.get(q.flag, True):
                out += statement_problems(r, q, version, state.schema)
    return out + missing_routes(r, state)


def missing_routes(r: Release, state: State) -> list[dict]:
    """Released apps cannot be rolled back, so they keep calling the routes they were built for."""
    old_api = [s.name for s in r.old if s.platform == "argocd" and "previous" in state.running.get(s.name, ())]
    if r.routes is None or not old_api:
        return []
    total = sum(n for _, _, n in r.calls)
    lost: dict[str, list[tuple[str, int]]] = {}
    for version, route, count in r.calls:
        if plain_route(route) not in r.routes and not app_stopped(r, state, route):
            lost.setdefault(route, []).append((version, count))
    out = []
    for route, callers in lost.items():
        share = 100 * sum(n for _, n in callers) / total if total else 0
        who = ", ".join(sorted({v for v, _ in callers}))
        out.append(problem("Released apps", f"{share:.0f}% of app calls go to {route}, which the old API does not have. "
                                            f"App {who} is on phones and cannot be rolled back.",
                           service=old_api[0], release="previous", where=route, code=404))
    return out


def route_flag(r: Release, route: str) -> str:
    """The flag in front of a route, when every statement of that route is behind the same one."""
    flags = {q.flag for q in r.current if plain_route(q.where) == plain_route(route)}
    return flags.pop() if len(flags) == 1 else ""


def app_stopped(r: Release, state: State, route: str) -> bool:
    flag = r.flags.get(route_flag(r, route))
    return bool(flag) and not state.flags[flag.key] and "mobile" in flag.read_by


def risks_of_old_release(r: Release, state: State, services: set[str]) -> list[dict]:
    """Changes MySQL accepts but the old code was never built for."""
    out, seen = [], set()
    new_values: dict[tuple[str, str], set[str]] = {}
    for q in r.current:
        for w in _writes(q, r.after):
            table, old = r.after.tables[w.table], r.before.tables.get(w.table)
            was = old.get(w.column) if old else None
            now = table.get(w.column)
            if was and was.type == "enum" and now and now.type == "enum" and w.value and w.value.kind == "str":
                value = literal(w.value)
                if value.lower() not in [a.lower() for a in was.args]:
                    new_values.setdefault((w.table, was.name), set()).add(value)
    for (table, column), values in new_values.items():
        listed = ", ".join(f"'{v}'" for v in sorted(values))
        readers = [q for q in r.previous if q.service in services and any(t.text == table for t in q.statement.tokens)]
        if readers and (table, column) not in state.old_seen:
            state.old_seen.add((table, column))
            out.append(problem(
                "Data", f"Rows written since the release may hold {column} {listed}, a value the old code has never seen. "
                        f"Count them: SELECT COUNT(*) FROM {table} WHERE {column} IN ({listed});",
                "look", release="previous", service=readers[0].service, where=f"{table}.{column}"))
    for q in r.previous:
        if q.service not in services:
            continue
        for w in _writes(q, r.before):
            old, now = r.before.tables[w.table], state.schema.tables.get(w.table)
            col = now.get(w.column) if now else None
            if not col or w.value or (w.table, w.column) in seen:
                continue
            was = old.get(w.column)
            what = ""
            if now.unique_on(w.column) and not old.unique_on(w.column):
                what = "is unique now, so a repeated value gets error 1062"
            elif now.foreign_on(w.column) and not old.foreign_on(w.column):
                what = "has a foreign key now, so an unknown value gets error 1452"
            elif was and was.shape != col.shape and not (
                    was.type == col.type == "enum" and set(was.args) <= set(col.args)) and not (
                    was.type == col.type == "varchar" and int(col.args[0]) >= int(was.args[0])):
                what = f"changed from {was.type_sql} to {col.type_sql}, so a value that was fine may be refused"
            if what:
                seen.add((w.table, w.column))
                out.append(_hit(q, "previous", "look", f"{w.table}.{w.column} {what}"))
    return out


def _writes(q: Query, schema: Schema) -> list:
    try:
        return writes(q.statement, schema)
    except NotRead:
        return []


def start_problems(r: Release, state: State, service: Service, how: str) -> list[dict]:
    out = []

    def no(layer: str, text: str) -> None:
        out.append(problem(layer, text, service=service.name, release="previous", where="start"))

    if service.platform == "argocd":
        if how == "rollback" and state.autosync:
            no("Argo CD", "rollback cannot be initiated when auto-sync is enabled")
        if how == "git" and r.migrates_on_sync and not state.hook_history_ok:
            no("Argo CD", hook_text(r))
    elif not service.active and service.revision not in state.registered:
        no("Amazon ECS", f"Task definition {service.revision} is INACTIVE. A service cannot be updated to it.")
    image = service.image.rsplit("/", 1)[-1]
    if r.images is not None and image and image not in r.images and service.name not in state.rebuilt:
        no("Container image", f"{image} is no longer in the registry, so the old version cannot be pulled")
    for d in r.deleted:
        if d.address not in state.restored and uses(service, d):
            no("Infrastructure", f"{d.names[-1] if d.type != 'aws_secretsmanager_secret' else secret_name(d)} was deleted "
                                 f"by this release ({d.address}) and the old {service.name} needs it to start")
    return out


def secret_name(d) -> str:
    return next((n for n in d.names if not n.startswith("arn:")), d.names[0])


def uses(service: Service, d) -> bool:
    return any(ref == n or (n.startswith(("arn:", "http")) and ref.startswith(n)) for ref in service.refs for n in d.names)


def hook_text(r: Release) -> str:
    name = r.migration or "(the migration of this release)"
    return (f"The old migration job runs first and stops: The migration directory is corrupt, "
            f"the following files are missing: {name}")


def ddl(r: Release, state: State, sql: str) -> tuple[list[dict], float]:
    out, minutes = [], 0.0
    found = statements(sql)
    if not found:
        out.append(problem("Database", "This step has no SQL in it"))
    for s in found:
        line = {"sql": s.text, "line": s.line, "where": "SQL of this step"}
        before = state.schema.copy()
        try:
            if s.tokens and s.tokens[0].word("INSERT", "UPDATE", "DELETE", "REPLACE", "SELECT"):
                for p in check(s, state.schema, r.settings["strict_sql"]):
                    out.append(problem("Database", p.message, "broken" if p.level == "error" else "look",
                                       code=p.code, **line))
                continue
            change = state.schema.apply(s)
        except SqlError as e:
            out.append(problem("Database", e.message, code=e.code, **line))
            continue
        except (NotRead, IndexError, ValueError, AttributeError) as e:
            out.append(problem("Database", f"Not understood, so it counts as a failure: {e}", **line))
            continue
        cost, more = _cost(r, change, line)
        minutes += cost
        out += more + _losses(r, change, before, line)
    return out, minutes


def _cost(r: Release, change: Change, line: dict) -> tuple[float, list[dict]]:
    if not change.rebuilds:
        return 0, []
    table = change.tables[0] if change.tables else "the table"
    size = r.size(table)
    if size is None:
        return 0, [problem("Database", f"MySQL has to rebuild {table} ({change.algorithm}) and its size is not known",
                           "broken" if change.blocks_writes else "look", **line)]
    minutes = size / r.settings["rebuild_mb_per_minute"]
    text = f"ALGORITHM={change.algorithm} rebuilds {table} ({size:,.0f} MB), about {_minutes(minutes)}"
    if change.blocks_writes and minutes >= 0.5:
        return minutes, [problem("Database", f"{text}, and blocks writes to it all that time", **line)]
    return minutes, [problem("Database", f"{text}, while writes go on", "look", **line)] if minutes >= 0.5 else []


def _minutes(m: float) -> str:
    return f"{m:.0f} min" if m >= 1 else "less than 1 min"


def _losses(r: Release, change: Change, before: Schema, line: dict) -> list[dict]:
    """Data the new release has written that this change throws away."""
    out = []
    written = {}
    for q in r.current:
        for w in _writes(q, before):
            written.setdefault((w.table, w.column.lower()), []).append(w)
    for table, column in change.dropped:
        old = r.before.tables.get(table)
        if (table, column.lower()) in written or (old and old.get(column)):
            out.append(problem("Data", f"{table}.{column} is dropped. Everything written to it is lost", **line))
    for table, column, values in change.narrowed:
        hit = [v for v in values if any(w.value and w.value.kind == "str" and literal(w.value).lower() == v.lower()
                                        for w in written.get((table, column.lower()), []))]
        if hit:
            listed = ", ".join(f"'{v}'" for v in hit)
            out.append(problem("Data", f"Data truncated for column '{column}': the change stops if one row already "
                                       f"holds {listed}, which the new release writes", code=1265, **line))
    return out


def run(r: Release, steps: list[dict]) -> dict:
    services = {s.name for s in r.old + r.new}
    state = State(r.after.copy(), {s: {"current"} for s in services}, {k: f.on for k, f in r.flags.items()},
                  bool(r.app.get("autosync")))
    now = standing(r, state)
    known = already = {_key(p) for p in now}
    rows, clock, healed, started = [], 0.0, None, set()
    for s in steps:
        if s.get("skip"):
            rows.append(s | {"problems": [], "status": "skipped", "at": clock})
            continue
        found, minutes = apply(r, state, s)
        clock += minutes
        if s["kind"] == "start":
            healed = clock
            started |= set(s["services"])
        after = [] if s["kind"] == "start" else standing(r, state)
        problems = []
        for p in _once(found + after):
            problems.append(p | {"new": _key(p) not in known, "before": _key(p) in already})
        known = {_key(p) for p in problems} | already
        level = {p["level"] for p in problems if not p["before"] and (p["new"] or p["level"] == "broken")}
        status = "broken" if "broken" in level else "look" if "look" in level else "ok"
        rows.append(s | {"problems": problems, "status": status, "minutes": minutes, "at": clock})
    wanted = {s.name for s in r.old}
    rolled_back = all(state.running[s] == {"previous"} for s in wanted)
    left = [] if not started else [f"{s} still runs the new release" for s in sorted(wanted)
                                   if state.running[s] != {"previous"}]
    stuck = sum(_key(p) in already and p["level"] == "broken" for p in standing(r, state))
    if stuck:
        left.append(f"{stuck} failure{'s' * (stuck != 1)} from before the first step remain{'s' * (stuck == 1)}")
    return {"steps": rows, "before": now, "rolled_back": rolled_back, "left": left,
            "safe": not left and all(x["status"] in ("ok", "look", "skipped") for x in rows),
            "broken_steps": sum(x["status"] == "broken" for x in rows),
            "minutes": healed if healed is not None else clock, "total_minutes": clock}


def _key(p: dict) -> tuple:
    return p["layer"], p["service"], p["release"], p["where"], p["line"], p["text"]


def _once(problems: list[dict]) -> list[dict]:
    return list({_key(p): p for p in problems}.values())


def apply(r: Release, state: State, s: dict) -> tuple[list[dict], float]:
    kind, conf = s["kind"], r.settings
    small = conf["small_step_minutes"]
    if kind == "flag_off":
        if s["flag"] not in state.flags:
            return [problem("Feature flags", f"There is no flag named {s['flag']}")], 0
        state.flags[s["flag"]] = False
        return [], conf["flag_minutes"]
    if kind == "autosync_off":
        state.autosync = False
    elif kind == "restore":
        state.restored.add(s["address"])
    elif kind == "register":
        state.registered |= {x.revision for x in r.old if x.name == s["service"]}
    elif kind == "rebuild":
        state.rebuilt.add(s["service"])
        return [], conf["image_build_minutes"]
    elif kind == "ddl":
        found, minutes = ddl(r, state, s["sql"])
        return found, small + minutes
    elif kind == "start":
        return start(r, state, s)
    elif kind == "git_revert":
        state.hook_history_ok = True
        return [], small + (conf["image_build_minutes"] if r.migrates_on_sync else 0)
    elif kind == "autosync_on":
        state.autosync = True
        if not state.hook_history_ok and any(x.platform == "argocd" for x in r.old):
            for x in r.new:
                if x.platform == "argocd":
                    state.running[x.name] = {"current"}
            return [problem("Argo CD", f"Git still holds {r.app.get('now', 'the new revision')}, so auto-sync deploys the "
                                       "bad release again")], small
    return [], small


def start(r: Release, state: State, s: dict) -> tuple[list[dict], float]:
    """Old and new pods serve side by side during a rolling update, so both must work with the same database."""
    group = [x for x in r.old if x.name in s["services"]]
    found = [p for x in group for p in start_problems(r, state, x, s.get("how", ""))]
    for x in group:
        state.running[x.name] = {"current", "previous"}
    overlap = standing(r, state)
    for x in group:
        state.running[x.name] = {"previous"}
    if s.get("how") == "git":
        state.hook_history_ok = True
    found += overlap + standing(r, state) + risks_of_old_release(r, state, {x.name for x in group})
    ecs = any(x.platform == "ecs" for x in group)
    return found, r.settings["ecs_rollout_minutes" if ecs else "argo_rollout_minutes"]
