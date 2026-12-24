"""Finds the ways out of a bad release, rehearses each one and picks the fastest that breaks nothing."""
from shlex import quote as sh

from .bundle import Release, plain_route
from .queries import Problem, check, writes
from .rehearse import State, app_stopped, route_flag, run, secret_name, start_problems, uses
from .schema import NO_LITERAL_DEFAULT, Column, Schema
from .sqltext import NotRead, SqlError, statements

NUMBERS = {"decimal", "float", "double"}


def suggested_default(col: Column) -> str:
    if col.type.endswith("int") or col.type in NUMBERS:
        return "0"
    if col.type in ("varchar", "char"):
        return "'unknown'" if int((col.args or ["1"])[0]) >= 7 else "''"
    if col.type in NO_LITERAL_DEFAULT:
        return "('{}')" if col.type == "json" else "('')"
    return {"date": "'1970-01-01'", "datetime": "'1970-01-01 00:00:00'", "timestamp": "'1970-01-02 00:00:00'",
            "time": "'00:00:00'"}.get(col.type, "''")


def quote(name: str) -> str:
    return name if name.replace("_", "a").isalnum() and name.isascii() else "`" + name.replace("`", "``") + "`"


def definition(col: Column, nullable: bool | None = None) -> str:
    c = Column(col.name, col.type, col.args, col.unsigned, col.nullable if nullable is None else nullable, col.default)
    return f"{quote(col.name)} {c.sql()}"


def repair_for(p: Problem, r: Release, schema: Schema) -> str | None:
    """One ALTER clause that lets the old statement run again without breaking the new one, if there is one."""
    for name in p.tables:
        table, old = schema.tables.get(name), r.before.tables.get(name)
        if not table:
            continue
        col, was = table.get(p.column), old.get(p.column) if old else None
        head = f"ALTER TABLE {quote(name)}\n  "
        if p.code == 1364 and col:
            if was and was.default is not None:
                return f"{head}ALTER COLUMN {quote(col.name)} SET DEFAULT {was.default}"
            if table.foreign_on(col.name) or table.unique_on(col.name):
                return f"{head}MODIFY COLUMN {definition(col, True)}"  # no made-up value can be right here
            return f"{head}ALTER COLUMN {quote(col.name)} SET DEFAULT {suggested_default(col)}"
        if p.code == 1048 and col and was and was.nullable:
            return f"{head}MODIFY COLUMN {definition(col, True)}"
        if p.code == 1265 and col and was and was.type == col.type == "enum":
            low = [a.lower() for a in col.args]
            wide = Column(col.name, "enum", col.args + [a for a in was.args if a.lower() not in low], False,
                          col.nullable, col.default)
            return f"{head}MODIFY COLUMN {definition(wide)}"
        if p.code == 1054 and not col and was and not old_release_writes(r, name, was.name):
            now = next((new for change in r.up for t, before, new in change.renamed
                        if t == name and before.lower() == was.name.lower()), None)
            if now and table.get(now):
                return (f"{head}ADD COLUMN {quote(was.name)} {was.type_sql} "
                        f"GENERATED ALWAYS AS ({quote(now)}) VIRTUAL")
    return None


def old_release_writes(r: Release, table: str, column: str) -> bool:
    for q in r.previous:
        try:
            if any(w.table == table and w.column.lower() == column.lower() for w in writes(q.statement, r.before)):
                return True
        except NotRead:
            continue
    return False


def bridge(r: Release) -> str:
    """Repair SQL, built one clause at a time against the schema the clause before it left behind."""
    schema, out = r.after.copy(), []
    for _ in range(50):
        clause = None
        for q in r.previous:
            try:
                found = check(q.statement, schema, r.settings["strict_sql"])
            except NotRead:
                continue
            clause = next((c for p in found if (c := repair_for(p, r, schema))), None)
            if clause:
                break
        if not clause:
            break
        trial = schema.copy()
        try:
            change = trial.apply(statements(clause)[0])
        except (NotRead, SqlError):
            break
        schema = trial
        out.append(f"{clause}, ALGORITHM={change.algorithm}{', LOCK=NONE' if change.algorithm == 'INPLACE' else ''};")
    return "\n\n".join(out)


def _step(kind: str, title: str, why: str, command: str = "", **more) -> dict:
    return {"id": more.pop("id", kind), "kind": kind, "title": title, "why": why, "command": command, "skip": False} | more


def flag_off(r: Release, flag: str, why: str) -> dict:
    return _step("flag_off", f"Turn off {flag}", why, f"# in your flag tool: {flag} = off", id=f"flag:{flag}", flag=flag)


def starts(r: Release, how: str) -> list[dict]:
    out = []
    argo = [s.name for s in r.old if s.platform == "argocd"]
    if argo:
        app = r.app or {"name": "APP", "back_id": "ID", "back_revision": "REVISION", "now": "BAD_COMMIT"}
        if how == "git":
            out.append(_step("start", f"Revert {app['now']} in Git and let Argo CD sync",
                             "The merge is undone, so the old manifests are what Argo CD applies.",
                             f"git revert --no-edit {sh(app['now'])} && git push\nargocd app wait {sh(app['name'])} --health",
                             id="start:argocd", services=argo, how="git"))
        else:
            out.append(_step("start", f"Roll {', '.join(argo)} back with Argo CD",
                             f"History entry {app['back_id']} is revision {app['back_revision']}. This command applies the "
                             "old manifests and skips sync hooks, so the old migration job does not run.",
                             f"argocd app rollback {sh(app['name'])} {app['back_id']}\n"
                             f"argocd app wait {sh(app['name'])} --health", id="start:argocd", services=argo, how="rollback"))
    for s in r.old:
        if s.platform == "ecs":
            out.append(_step("start", f"Point {s.name} on ECS back to {s.revision}", "The old task definition is reused.",
                             f"aws ecs update-service --cluster \"$CLUSTER\" --service {sh(s.name)} --task-definition {sh(s.revision)}\n"
                             f"aws ecs wait services-stable --cluster \"$CLUSTER\" --services {sh(s.name)}",
                             id=f"start:{s.name}", services=[s.name], how="ecs"))
    return out


def autosync_off(r: Release) -> list[dict]:
    if not r.app.get("autosync"):
        return []
    return [_step("autosync_off", f"Pause auto-sync on {r.app['name']}",
                  "Argo CD refuses a rollback while auto-sync is on. If another Application or an ApplicationSet manages "
                  "this one, change it there, or the setting comes straight back.",
                  f"argocd app set {sh(r.app['name'])} --sync-policy none")]


def prepare(r: Release) -> list[dict]:
    """Steps that make the old workloads able to start at all."""
    state = State(r.after, {}, {}, False, hook_history_ok=True)
    out, done = [], set()
    for s in r.old:
        for d in r.deleted:
            if uses(s, d) and d.address not in done and d.type == "aws_secretsmanager_secret" and d.recovery_days:
                done.add(d.address)
                out.append(_step(
                    "restore", f"Bring back the secret {secret_name(d)}",
                    f"Deleted secrets can be restored for {d.recovery_days} days. It is outside the Terraform state "
                    "afterwards, so import it again before the next apply.",
                    f"aws secretsmanager restore-secret --secret-id {sh(secret_name(d))}\n"
                    f"# after the revert is merged: terragrunt import {sh(d.address)} {sh(d.names[0])}",
                    id=f"restore:{d.address}", address=d.address))
        layers = {p["layer"] for p in start_problems(r, state, s, "")}
        if "Container image" in layers:
            out.append(_step("rebuild", f"Build the old image of {s.name} again",
                             "The registry no longer has it. Build from the old tag, not from main.",
                             f"gh workflow run build.yml --ref {sh(s.image.rsplit(':', 1)[-1])}", id=f"rebuild:{s.name}",
                             service=s.name))
        if "Amazon ECS" in layers:
            out.append(_step("register", f"Register {s.revision} again",
                             "An INACTIVE revision cannot be used by a service. Registering the same file makes a new one.",
                             "aws ecs register-task-definition --cli-input-json file://ecs/worker.previous.json",
                             id=f"register:{s.name}", service=s.name))
    return out


def repaired(r: Release) -> list[dict]:
    steps = []
    state = State(r.after, {}, {k: f.on for k, f in r.flags.items()}, False)
    for route in dict.fromkeys(route for _, route, _ in r.calls):
        flag = route_flag(r, route)
        if r.routes is not None and plain_route(route) not in r.routes and state.flags.get(flag):
            state.flags[flag] = False
            if app_stopped(r, state, route):
                steps.append(flag_off(r, flag, f"Released apps call {route}, which the old API does not have. "
                                               "Phones read this flag, so they stop calling it."))
    steps += autosync_off(r) + prepare(r)
    sql = bridge(r)
    if sql:
        steps.append(_step("ddl", "Repair the database so both releases can use it",
                           "Old and new pods run side by side during the switch. The ALGORITHM clause makes MySQL refuse "
                           "a table copy instead of starting one.",
                           "SET SESSION lock_wait_timeout = 5;  -- give up instead of queueing behind a long query",
                           sql=sql))
    steps += starts(r, "rollback")
    if r.app and any(s.platform == "argocd" for s in r.old):
        keep = r.migration or "the new migration file"
        paused = bool(r.app.get("autosync"))
        old_tag = next(s.image for s in r.old if s.platform == "argocd").rsplit(":", 1)[-1]
        rebuild = r.migrates_on_sync
        command = ("# in the repository of the application\n"
                   "git revert --no-commit RELEASE_COMMIT\n"
                   f"git restore --source=HEAD --staged --worktree migrations/   # keeps {keep}\n"
                   "git commit -m 'Revert the release, keep its migration' && git push")
        if sql and "knex" in r.hook:
            command += ("\n# add the repair as migrations/ROLLBACK_REPAIR.js and tell knex it has run:\n"
                        "# INSERT INTO knex_migrations (name, batch, migration_time)\n"
                        "#   SELECT 'ROLLBACK_REPAIR.js', MAX(batch) + 1, NOW() FROM knex_migrations;")
        command += ("\n# wait for the image build, then point the manifests in Git at that new image, "
                    f"not at {old_tag}" if rebuild else "\n# then point the manifests in Git back at the old image")
        steps.append(_step(
            "git_revert", "Merge the revert, keep the migration files" + (", build a new image" if rebuild else ""),
            f"The database has already run {keep}. " + (
                f"Image {old_tag} does not hold that file, so its migration job would stop the next sync. "
                "Old code plus the file needs a new image." if rebuild else "Keep the file, so the history stays complete.")
            + (" The repair becomes a migration too, recorded as run." if sql else ""), command))
        if paused:
            steps.append(_step("autosync_on", f"Turn auto-sync on again for {r.app['name']}",
                               "Git and the cluster agree again, so the next merge deploys as usual.",
                               f"argocd app set {sh(r.app['name'])} --sync-policy automated{r.app['sync_flags']}"))
    return steps


def advise(r: Release) -> dict:
    failing = r.settings["failing"]
    options = []

    def add(key: str, title: str, steps: list[dict]) -> None:
        rehearsal = run(r, steps)
        verdict = "breaks" if not rehearsal["safe"] else "works, not all checked" if r.partly_checked else "works"
        options.append({"key": key, "title": title, "steps": steps, "rehearsal": rehearsal, "verdict": verdict,
                        "minutes": round(rehearsal["minutes"]), "reason": reason(rehearsal)})

    flag = r.flags.get(route_flag(r, failing))
    if flag and flag.on:
        add("flag", f"Turn off {flag.key}", [flag_off(r, flag.key, f"{failing} is behind this flag.")])
    add("press", "Press rollback", starts(r, "rollback"))
    if any(s.platform == "argocd" for s in r.old):
        add("revert", "Revert the merge in Git", starts(r, "git"))
    if r.down_sql.strip():
        add("down", "Run the down migration, then roll back",
            autosync_off(r) + [_step("ddl", "Run the down migration", "It puts the old schema back.", sql=r.down_sql.strip())]
            + starts(r, "rollback"))
    steps = repaired(r)
    add("repair", f"{'Repair' if any(s['kind'] == 'ddl' for s in steps) else 'Prepare'} first, then roll back", steps)
    hotfix = round(r.settings["hotfix_minutes"])
    options.append({"key": "forward", "title": "Leave it and fix forward", "steps": [], "rehearsal": None,
                    "verdict": "not rehearsed", "minutes": hotfix,
                    "reason": "Users keep the errors until the hotfix is out. The time is your own estimate."})

    usable = [o for o in options if o["verdict"] != "breaks"]
    best = min(usable, key=lambda o: o["minutes"])
    return {"options": options, "recommended": best["key"], "headline": headline(best, options, flag),
            "coverage": r.coverage, "settings": r.settings,
            "failing_choices": list(dict.fromkeys(q.where for q in r.current)), "facts": facts(r),
            "failing_flag": flag.key if flag else "", "before": [p for p in run(r, [])["before"] if p["level"] == "broken"]}


def broken(rehearsal: dict) -> list[dict]:
    seen = {}
    for s in rehearsal["steps"]:
        for p in s["problems"]:
            if p["level"] == "broken" and not p["before"]:
                seen[(p["layer"], p["service"], p["release"], p["where"], p["line"], p["text"])] = p
    return list(seen.values())


def reason(rehearsal: dict) -> str:
    bad = broken(rehearsal)
    if not bad and rehearsal["left"]:
        return "; ".join(rehearsal["left"]) + "."
    if not bad:
        looks = sum(p["level"] == "look" and p["new"] for s in rehearsal["steps"] for p in s["problems"])
        return "Nothing breaks at any step." + (f" {looks} thing{'s' * (looks != 1)} to look at by hand." if looks else "")
    parts = []
    if any("auto-sync is enabled" in p["text"] for p in bad):
        parts.append("Argo CD refuses while auto-sync is on")
    if any("migration job" in p["text"] for p in bad):
        parts.append("the old migration job stops the sync")
    if any("bad release again" in p["text"] for p in bad):
        parts.append("auto-sync brings the bad release back")
    parts += [f"the old {p['service']} cannot start" for p in bad if p["where"] == "start" and p["layer"] != "Argo CD"]
    for release, name in (("previous", "old"), ("current", "running")):
        hit = {(p["service"], p["where"], p["line"]) for p in bad if p["layer"] == "Database" and p["release"] == release}
        if hit:
            parts.append(f"{len(hit)} statement{'s' * (len(hit) != 1)} of the {name} release fail")
    if any(p["layer"] == "Data" for p in bad):
        parts.append("data written since the release is lost")
    if any(p["layer"] == "Released apps" for p in bad):
        parts.append("released apps call a missing route")
    if any(p["layer"] == "Database" and not p["release"] for p in bad):
        parts.append("the schema change itself is refused or blocks writes")
    text = "; ".join(dict.fromkeys(parts)) or bad[0]["text"]
    return text[0].upper() + text[1:] + "."


def headline(best: dict, options: list[dict], flag) -> dict:
    press = next(o for o in options if o["key"] == "press")
    minutes = f"{best['minutes']} min"
    if best["key"] == "flag":
        return {"do": f"Turn off {flag.key}. No rollback needed.",
                "why": f"What fails is behind this flag, so the errors stop in {minutes} and nothing else changes."}
    if best["key"] == "press":
        return {"do": f"Press rollback. It is safe, {minutes}.",
                "why": "The old release can start and every one of its statements runs on the migrated database."}
    if best["key"] == "forward":
        repair = next(o for o in options if o["key"] == "repair")
        why = (f"The repaired rollback works but takes {repair['minutes']} min, longer than your hotfix."
               if repair["verdict"] != "breaks" else f"Even with a repair the rollback breaks: {repair['reason']}")
        return {"do": f"Do not roll back. Ship the hotfix, {minutes}.", "why": why}
    count = len(broken(press["rehearsal"]))
    if best["key"] == "repair" and count:
        return {"do": f"Do not press rollback yet. {best['title']}: {minutes}.",
                "why": f"Pressing rollback now causes {count} new failures. With the safe steps there are none."}
    return {"do": f"{best['title']}: {minutes}.", "why": best["reason"]}


def facts(r: Release) -> dict:
    def tag(s) -> str:
        return s.image.rsplit(":", 1)[-1]

    new = {s.name: s for s in r.new}
    return {"services": [{"name": s.name, "platform": s.platform, "old": tag(s),
                          "new": tag(new[s.name]) if s.name in new else "removed"} for s in r.old],
            "migration": r.migration, "autosync": r.app.get("autosync"),
            "apps": sorted({v for v, route, _ in r.calls if r.routes is not None and plain_route(route) not in r.routes}),
            "flags_on": [f.key for f in r.flags.values() if f.on]}
