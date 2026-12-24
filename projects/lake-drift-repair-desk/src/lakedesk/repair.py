"""Four ways out of a drifted table. Each is carried out on a copy and checked before it may touch the real one."""
import json
import shutil
import tempfile
from pathlib import Path

import yaml

from .lake import TYPES, LakeError, Table, connect, footer, patch_terraform, readable, rows_in, sha

NEAR_SHARE = 0.8
LEAD = 0.2
EMPTY_JUMP = 0.2
ASIDE_SHARE = 0.05
OPTIONS = {
    "rerun": "Run the job again",
    "change_table": "Change the table",
    "rewrite": "Rewrite the new files",
    "hold": "Hold the new runs back",
}
NUMBERS = {"tinyint", "smallint", "int", "bigint", "float", "double"}


def _runs(table: Table) -> tuple[list[str], list[str]]:
    drift = table.drift()["runs"]
    return [r for r in table.pointer() if r not in drift], sorted(drift)


def shape(table: Table) -> tuple[list[str], dict[str, str], dict[str, str]]:
    """Missing columns, clashing columns and new columns over all drifted runs; the newest file wins."""
    want, have = table.definition().types(), {}
    missing: set[str] = set()
    pointer = table.pointer()
    for run in _runs(table)[1]:
        for p in pointer[run]:
            f = footer(p)
            have |= f
            missing |= want.keys() - f.keys()
    clash = {c: t for c, t in have.items() if c in want and not readable(t, want[c])}
    return sorted(missing), clash, {c: t for c, t in have.items() if c not in want}


def _near(table: Table, old: str, new: str) -> tuple[int, int]:
    """For how many keys does the new column sit where the old one was: earlier low to high, plus 2 or 10%."""
    d = table.definition()
    good, bad = _runs(table)
    pointer = table.pointer()
    before = [p for r in good for p in pointer[r] if {old, d.key} <= footer(p).keys()]
    after = [p for r in bad for p in pointer[r] if {new, d.key} <= footer(p).keys()]
    if not before or not after:
        return 0, 0
    number = d.types()[old] in NUMBERS and footer(after[0])[new] in NUMBERS
    test = ('EXISTS (SELECT 1 FROM b WHERE b.k = a.k AND b.lo - greatest(2, 0.1 * abs(b.lo)) <= a.v '
            'AND a.v <= b.hi + greatest(2, 0.1 * abs(b.hi)))' if number
            else "EXISTS (SELECT 1 FROM e WHERE e.k = a.k AND CAST(e.v AS VARCHAR) = CAST(a.v AS VARCHAR))")
    con = connect()
    try:
        con.execute(f'CREATE TEMP TABLE e AS SELECT "{d.key}" AS k, "{old}" AS v FROM read_parquet(?)', [before])
        if number:
            con.execute("CREATE TEMP TABLE b AS SELECT k, min(v) AS lo, max(v) AS hi FROM e GROUP BY k")
        con.execute(f'CREATE TEMP TABLE a AS SELECT "{d.key}" AS k, "{new}" AS v FROM read_parquet(?)', [after])
        return con.execute(f"SELECT count(*) FILTER (WHERE {test}), count(*) FROM a WHERE k IN (SELECT k FROM e)"
                           ).fetchone()
    finally:
        con.close()


def suggest(table: Table) -> dict[str, dict]:
    """For each missing column, which new column carries its values. Names are not looked at."""
    missing, _, extra = shape(table)
    out = {}
    for old in missing:
        found = []
        for new, t in extra.items():
            near, of = _near(table, old, new)
            found.append({"column": new, "type": t, "near": near, "of": of})
        found.sort(key=lambda c: -(c["near"] / c["of"] if c["of"] else 0))
        shares = [c["near"] / c["of"] if c["of"] else 0 for c in found] + [0, 0]
        ok = found and shares[0] >= NEAR_SHARE and shares[0] - shares[1] >= LEAD
        out[old] = {"candidates": found, "winner": found[0]["column"] if ok else None}
    return out


def make_rule(table: Table, mapping: dict[str, str]) -> str:
    d = table.definition()
    return yaml.safe_dump({"table": d.name, "columns": {
        n: {"take": [n] + ([mapping[n]] if n in mapping else []), "as": t} for n, t in d.columns}},
        sort_keys=False)


def land(src: Path | str, rule: str, dst: Path, run: str) -> dict:
    """Writes src in the table's shape. A value that would be lost or altered sends its row to set_aside."""
    have = footer(str(src))
    select, bad, used = [], [], set()
    for name, r in yaml.safe_load(rule)["columns"].items():
        source = next((c for c in r["take"] if c in have), None)
        if source is None:
            continue
        used.add(source)
        ft, to = have[source], TYPES[r["as"]]
        cast = f'TRY_CAST("{source}" AS {to})'
        select.append(f'{cast} AS "{name}"')
        if ft == r["as"]:
            continue
        lost = f"{cast} IS NULL"
        if ft in NUMBERS and r["as"] in NUMBERS | {"boolean"}:
            lost += f' OR CAST({cast} AS DOUBLE) <> CAST("{source}" AS DOUBLE)'
        elif ft == "string" and r["as"] in NUMBERS - {"float", "double"}:
            lost += f' OR TRY_CAST("{source}" AS DECIMAL(38, 9)) IS DISTINCT FROM CAST({cast} AS DECIMAL(38, 9))'
        bad.append((source, r["as"], f'("{source}" IS NOT NULL AND ({lost}))'))
    select += [f'"{c}"' for c in have if c not in used]
    any_bad = " OR ".join(b[2] for b in bad) or "false"
    dst.parent.mkdir(parents=True, exist_ok=True)
    con = connect()
    try:
        con.execute("CREATE TEMP TABLE raw AS SELECT row_number() OVER () AS _n, * "
                    "FROM read_parquet(?, hive_partitioning = false)", [str(src)])
        total = con.execute("SELECT count(*) FROM raw").fetchone()[0]
        aside: dict[int, dict] = {}
        for source, to, cond in bad:
            cur = con.execute(f"SELECT * FROM raw WHERE {cond} ORDER BY _n")
            cols = [c[0] for c in cur.description]
            for n, *values in cur.fetchall():
                rec = {c: v if v is None or isinstance(v, (int, float, str, bool)) else str(v)
                       for c, v in zip(cols[1:], values, strict=True)}
                why = f"{source}: {rec[source]!r} is not a valid {to}"
                if n in aside:
                    aside[n]["why"] += "; " + why
                else:
                    aside[n] = {"run": run, "row": rec, "why": why}
        out = str(dst).replace("'", "''")
        con.execute(f"COPY (SELECT {', '.join(select)} FROM raw WHERE NOT ({any_bad}) ORDER BY _n) "
                    f"TO '{out}' (FORMAT parquet)")
        kept = con.execute("SELECT count(*) FROM read_parquet(?)", [str(dst)]).fetchone()[0]
    finally:
        con.close()
    if kept + len(aside) != total:
        raise LakeError(f"{total} rows went in but {kept + len(aside)} came out. Nothing was changed.")
    return {"rows": kept, "set_aside": list(aside.values())}


def _check_mapping(table: Table, mapping: dict[str, str]) -> None:
    missing, _, extra = shape(table)
    for old, new in mapping.items():
        if old not in missing or new not in extra:
            raise LakeError(f"{old} cannot be read from {new}: the new files do not have that pair.")
    if len(set(mapping.values())) != len(mapping):
        raise LakeError("Two columns cannot be read from the same new column.")


def _plan_rewrite(table: Table, mapping: dict[str, str]) -> dict:
    """The journal of a rewrite: every file that differs from the table, and where its new version goes."""
    d, pointer, files = table.definition().types(), table.pointer(), []
    for run in _runs(table)[1]:
        for p in pointer[run]:
            have = footer(p)
            if d.keys() - have.keys() or any(c in d and not readable(t, d[c]) for c, t in have.items()):
                files.append({"run": run, "from": p, "to": f"repair/run={run}/{Path(p).name}", "state": "waiting"})
    _, _, extra = shape(table)
    add = [[c, t] for c, t in extra.items() if c not in mapping.values()]
    return {"option": "rewrite", "mapping": mapping, "rule": make_rule(table, mapping), "add": add, "files": files}


def _write_files(table: Table, journal: dict, stop_during: int | None = None) -> dict | None:
    """Writes what is not yet done. A file counts as done only while its checksum still matches."""
    count = {"kept": 0, "written": 0}
    for i, f in enumerate(journal["files"], 1):
        to = table.root / f["to"]
        if f["state"] == "done" and to.exists() and sha(to) == f["sha"]:
            count["kept"] += 1
            continue
        f["state"] = "started"
        table.write_journal(journal)
        landed = land(f["from"], journal["rule"], to, f["run"])
        if i == stop_during:
            to.write_bytes(to.read_bytes()[: to.stat().st_size // 2])
            return None
        f.update(state="done", sha=sha(to), rows=landed["rows"], set_aside=landed["set_aside"])
        table.write_journal(journal)
        count["written"] += 1
    return count


def _switch(table: Table, tf: str, rule: str | None, pointer: dict, aside: list[dict], option: str) -> None:
    """Definition first, readers last: until the pointer is replaced everybody still reads the old files."""
    old = table.pointer()
    back = {"option": option, "tf": table.tf(), "rule": table.rule(), "set_tf": tf, "added": aside,
            "runs": {r: old[r] for r in old if pointer.get(r) != old[r]}}
    (table.root / "undo.json").write_text(json.dumps(back))
    table.write_tf(tf)
    table.write_rule(rule)
    table.write_set_aside(table.set_aside() + aside)
    table.write_pointer(pointer)


def _finish_rewrite(table: Table, journal: dict) -> None:
    pointer = table.pointer()
    new = {f["from"]: str(table.root / f["to"]) for f in journal["files"]}
    pointer = {run: [new.get(p, p) for p in paths] for run, paths in pointer.items()}
    add = [tuple(a) for a in journal["add"]]
    _switch(table, patch_terraform(table.tf(), {}, {}, set(), add), journal["rule"], pointer,
            [a for f in journal["files"] for a in f["set_aside"]], "rewrite")
    table.write_journal(None)


def changed_table(table: Table, mapping: dict[str, str]) -> str:
    missing, clash, extra = shape(table)
    return patch_terraform(table.tf(), mapping, clash, set(missing) - mapping.keys(),
                           [(c, t) for c, t in extra.items() if c not in mapping.values()])


def _carry_out(table: Table, option: str, mapping: dict[str, str], stop_during: int | None = None) -> dict:
    pointer, bad = table.pointer(), _runs(table)[1]
    if option == "rewrite":
        journal = _plan_rewrite(table, mapping)
        table.write_journal(journal)
        count = _write_files(table, journal, stop_during)
        if count is None:
            return {"stopped": True}
        _finish_rewrite(table, journal)
        return count
    if option == "change_table":
        _switch(table, changed_table(table, mapping), table.rule(), pointer, [], option)
    elif option == "hold":
        _switch(table, table.tf(), table.rule(), {r: p for r, p in pointer.items() if r not in bad}, [], option)
    else:
        for run in bad:
            for p in list(pointer[run]):
                again = table.root / "rerun" / f"run={run}" / f"retry-{Path(p).name}"
                again.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(p, again)
                pointer[run].append(str(again))
        _switch(table, table.tf(), table.rule(), pointer, [], option)
    return {"kept": 0, "written": 0}


def _null_shares(table: Table, columns: list[str]) -> dict[str, dict[str, float]]:
    name = table.definition().name
    picks = ", ".join(f'count(*) FILTER (WHERE "{c}" IS NULL) / count(*)' for c in columns)
    _, rows = table.rows(f'SELECT run, {picks} FROM "{name}" GROUP BY run ORDER BY run')
    return {c: {r[0]: r[i + 1] for r in rows} for i, c in enumerate(columns)}


def _repeats(table: Table) -> int:
    d = table.definition()
    if d.key not in d.types():
        return 0
    return table.rows(f'SELECT coalesce(sum(n - 1), 0) FROM (SELECT count(*) AS n FROM "{d.name}" '
                      f'WHERE "{d.key}" IS NOT NULL GROUP BY run, "{d.key}")')[1][0][0]


def _count(table: Table) -> int:
    return table.rows(f'SELECT count(*) FROM "{table.definition().name}"')[1][0][0]


def _content(table: Table, runs: list[str], columns: list[str]):
    listed = ", ".join(f"'{r}'" for r in runs) or "''"
    cols = ", ".join(f'"{c}"' for c in columns)
    return table.rows(f'SELECT run, {cols} FROM "{table.definition().name}" WHERE run IN ({listed}) ORDER BY ALL')[1]


def only_runs(table: Table, good: list[str]) -> Table:
    """The same table as its readers would see it with only these runs in place."""
    t = Table(table.root, table.govcloud, table.queries)
    only = {r: p for r, p in table.pointer().items() if r in good}
    t.pointer = lambda: only
    return t


def _checks(before: Table, after: Table, option: str, mapping: dict[str, str], aside: int) -> list[dict]:
    good, bad = _runs(before)
    d0, d1 = before.definition(), after.definition()
    out = []

    def add(key, label, ok, detail):
        out.append({"id": key, "label": label, "ok": ok, "detail": detail})

    errors = {q: r["error"] for q in after.queries if "error" in (r := after.query(q))}
    add("queries", "Every query on this table runs", not errors,
        "; ".join(f"{q}: {e}" for q, e in errors.items()) or f"{len(after.queries)} of {len(after.queries)} ran")

    watched = [c for c in d1.types() if c in d0.types() or (option == "change_table" and c in mapping.values())]
    try:
        empty = []
        for c, per_run in _null_shares(after, watched).items():
            low, high = min(per_run.values(), default=0), max(per_run.values(), default=0)
            if high - low > EMPTY_JUMP:
                worst = [r for r, s in per_run.items() if s - low > EMPTY_JUMP]
                empty.append(f"{c} is empty in {len(worst)} of {len(per_run)} runs")
        add("filled", "No column goes empty in some runs", not empty, "; ".join(empty) or "none does")
    except LakeError as e:
        add("filled", "No column goes empty in some runs", False, str(e))

    raw = before.pointer()
    want = sum(rows_in(p) for r in after.pointer() for p in raw.get(r, []))
    try:
        seen, twice = _count(after), _repeats(after)
        extra = twice - _repeats(before) if option == "rerun" else 0
        if aside:
            why = f"{want} rows arrived, {seen} can be read, {aside} would be set aside"
        elif seen != want:
            why = f"{want} rows arrived, readers would count {seen}"
        elif option == "hold":
            held = sum(rows_in(p) for paths in raw.values() for p in paths) - want
            why = f"{seen} rows in the runs that stay, {held} rows held back"
        else:
            why = f"{seen} rows, as delivered"
        add("once", "Every delivered row is there once", seen == want and extra <= 0, why)
    except LakeError as e:
        add("once", "Every delivered row is there once", False, str(e))

    if mapping and option in ("rewrite", "change_table"):
        notes, ok = [], True
        for old, new in mapping.items():
            near, of = _near(before, old, new)
            ok &= bool(of) and near / of >= NEAR_SHARE
            notes.append(f"{new} is close to the earlier {old} in {near} of {of} rows")
        add("values", "The new values sit where the old ones did", ok, "; ".join(notes))

    cols = list(d0.types())
    try:
        same = _content(only_runs(before, good), good, cols) == _content(only_runs(after, good), good, cols)
        add("earlier", f"The {len(good)} good runs still read the same", same,
            "compared value by value" if same else "their values change")
    except LakeError as e:
        add("earlier", f"The {len(good)} good runs still read the same", False, str(e))

    hours = after.hours_old()
    add("fresh", f"The newest data is at most {d1.freshness_hours:g} hours old", hours <= d1.freshness_hours,
        f"{hours:.1f} hours old" if hours != float("inf") else "no run is left to read")

    trouble = []
    for label, src in (("the next run", raw[bad[-1]][0]), ("GovCloud", str(before.govcloud))):
        types = _landed_types(after, src)
        wrong = [c for c, t in d1.columns if c in {*d0.types(), *mapping.values()}
                 and (c not in types or not readable(types[c], t))]
        if wrong:
            trouble.append(f"{label} would break on {', '.join(wrong)}")
    add("next", "It also works for the next run and in GovCloud, which still has the old release", not trouble,
        "; ".join(trouble) or "both read cleanly")
    return out


def _landed_types(table: Table, src: str) -> dict[str, str]:
    if not table.rule():
        return footer(src)
    to = table.root / "probe.parquet"
    land(src, table.rule(), to, "probe")
    return footer(str(to))


def _trial(table: Table, option: str, mapping: dict[str, str]) -> dict:
    with tempfile.TemporaryDirectory(dir=table.root.parent) as tmp:
        copy = table.copy(Path(tmp) / "copy")
        done = _carry_out(copy, option, mapping)
        back = json.loads((copy.root / "undo.json").read_text())
        aside = len(back["added"])
        checks = _checks(table, copy, option, mapping, aside)
        failed = {c["id"] for c in checks if c["ok"] is False}
        return {
            "option": option, "title": OPTIONS[option], "checks": checks, "passed": not failed,
            "files_written": done["written"], "set_aside": aside,
            "set_aside_rows": back["added"][:5],
            "only_set_aside": failed == {"once"} and aside > 0,
            "stopgap": option == "hold" and not failed & {"queries", "filled", "once", "earlier"},
            "answers": {q: copy.query(q) for q in copy.queries},
        }


def trials(table: Table, mapping: dict[str, str]) -> dict:
    if table.journal():
        raise LakeError("A repair of this table is unfinished. Resume it first.")
    missing, clash, _ = shape(table)
    if not _runs(table)[1]:
        return {"options": [], "advice": None}
    _check_mapping(table, mapping)
    options = [_trial(table, o, mapping) for o in OPTIONS if o != "rewrite" or missing or clash]
    return {"options": options, "advice": _advise(table, options, missing, clash, mapping)}


def _advise(table: Table, options: list[dict], missing: list[str], clash: dict[str, str],
            mapping: dict[str, str]) -> dict:
    by = {o["option"]: o for o in options}
    passed = sorted((o for o in options if o["passed"]), key=lambda o: o["files_written"])
    if passed:
        best = passed[0]
        alone = best["option"] == "change_table" and not missing and not clash
        files = f"{best['files_written']} file{'' if best['files_written'] == 1 else 's'}"
        why = {
            "change_table": "It passes every check and rewrites no file.",
            "rewrite": f"It is the only one that passes every check. It rewrites {files}.",
        }.get(best["option"], "It passes every check.")
        if best["option"] == "rewrite" and len(passed) > 1:
            why = f"It passes every check and rewrites {files}."
        if best["option"] == "change_table" and "rewrite" in by and by["rewrite"]["set_aside"]:
            why += f" Rewriting would lose {by['rewrite']['set_aside']} rows that do not fit the old type."
        return {"option": best["option"], "alone": alone, "stopgap": False, "set_aside": 0, "why": why}
    rewrite, hold = by.get("rewrite"), by["hold"]
    if rewrite and rewrite["only_set_aside"]:
        pointer = table.pointer()
        arrived = sum(rows_in(p) for r in _runs(table)[1] for p in pointer[r])
        if rewrite["set_aside"] / arrived <= ASIDE_SHARE:
            return {"option": "rewrite", "alone": False, "stopgap": False, "set_aside": rewrite["set_aside"],
                    "why": f"Everything passes except {rewrite['set_aside']} of {arrived} new rows, which are kept "
                           "apart for a person to correct."}
    open_columns = [m for m in missing if m not in mapping]
    if hold["stopgap"] and open_columns and shape(table)[2]:
        return {"option": "hold", "alone": False, "stopgap": True, "set_aside": 0,
                "why": f"{', '.join(open_columns)} has no match yet. If a new column carries it, match it in step 1 and "
                       "try again. Until then, holding the new runs back gives readers old but right answers."}
    wrong = []
    for old, new in mapping.items():
        near, of = _near(table, old, new)
        if not of or near / of < NEAR_SHARE:
            wrong.append(f"{new} does not carry the earlier values of {old}")
    if hold["stopgap"] and wrong:
        return {"option": "hold", "alone": False, "stopgap": True, "set_aside": 0,
                "why": f"{'; '.join(wrong)}. Choose another match in step 1, or hold the new runs back while you ask "
                       "the team that sends the data."}
    if hold["stopgap"]:
        return {"option": "hold", "alone": False, "stopgap": True, "set_aside": 0,
                "why": "No repair passes. Holding the new runs back gives readers old but right answers "
                       "while you ask the team that sends the data."}
    return {"option": None, "alone": False, "stopgap": False, "set_aside": 0,
            "why": "No way out passes. Check the table definition, then ask the team that sends the data."}


def start(table: Table, option: str, mapping: dict[str, str], stop_during: int | None = None,
          allow_set_aside: bool = False) -> dict:
    if option not in OPTIONS:
        raise LakeError("Unknown repair.")
    trial = next((o for o in trials(table, mapping)["options"] if o["option"] == option), None)
    if trial is None:
        raise LakeError("There is nothing here for this repair to do.")
    if not trial["passed"] and not trial["stopgap"]:
        if not trial["only_set_aside"]:
            bad = [c["label"].lower() for c in trial["checks"] if c["ok"] is False]
            raise LakeError(f"{OPTIONS[option]} failed its trial, so it cannot be run. Failed: {'; '.join(bad)}.")
        if not allow_set_aside:
            raise LakeError(f"{trial['set_aside']} rows would be set aside. Confirm that first.")
    return _carry_out(table, option, mapping, stop_during if option == "rewrite" else None)


def resume(table: Table) -> dict:
    journal = table.journal()
    if not journal:
        raise LakeError("There is no unfinished repair to resume.")
    count = _write_files(table, journal)
    _finish_rewrite(table, journal)
    return count


def can_undo(table: Table) -> bool:
    """Not while a repair is unfinished, and not when it would throw away a later edit of the definition."""
    path = table.root / "undo.json"
    if table.journal() or not path.exists():
        return False
    back = json.loads(path.read_text())
    return table.tf() == back["set_tf"] or back["set_tf"] == back["tf"]


def undo(table: Table) -> None:
    if table.journal():
        raise LakeError("This repair is unfinished. Resume it, then undo.")
    path = table.root / "undo.json"
    if not path.exists():
        raise LakeError("There is no repair to undo.")
    back = json.loads(path.read_text())
    if not can_undo(table):
        raise LakeError("You edited the table definition after this repair. Undoing it would lose your edit.")
    aside = [r for r in table.set_aside() if r not in back["added"]]
    table.write_pointer(table.pointer() | back["runs"])
    table.write_rule(back["rule"])
    table.write_set_aside(aside)
    if table.tf() == back["set_tf"]:
        table.write_tf(back["tf"])
    path.unlink()
