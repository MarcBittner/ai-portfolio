"""The visitor's actions on their set of servers."""

import shutil
import threading

from . import compose, host, report, runner, world

RULES = ("older", "same-name", "idle-same-network")
SAFE_RULE = "idle-same-network"
FIRST = "server-3"
OTHERS = [name for name in world.SERVERS if name != FIRST]
ORDER = [FIRST, *OTHERS]
RUN_LOCK = threading.Lock()  # one Ansible run at a time for everybody


class Refused(Exception):
    pass


def blocked(s):
    """For each action, why it cannot be pressed now ("" when it can)."""
    busy = "A run is going. Wait for it to finish." if s.job and s.job["running"] else ""
    safe = s.tryout and s.tryout["rule"] == SAFE_RULE and s.tryout["safe"]
    if not s.tryout:
        fix = "Try the fix first."
    elif not safe:
        fix = "This rule would take a network offline. Choose a rule that is safe on all six."
    else:
        fix = ""
    return {
        "find": busy,
        "tryout": busy or ("" if s.found else "Find the cause first."),
        "first": busy or ("Server 3 is already fixed." if s.first_done else fix),
        "others": busy or ("Fix server 3 first: one server goes before the rest." if not s.first_done
                           else "The others are already fixed." if s.others_done else fix),
        "again": busy or ("" if s.others_done else "Fix all six first."),
        "restart": busy or ("" if s.first_done else "Fix server 3 first."),
    }


def view(s):
    job = None
    if s.job:
        job = {key: s.job[key] for key in ("kind", "running", "progress", "waiting", "error")}
    return {"mode": "live", "rows": report.rows(s), "found": s.found, "tryout": s.tryout, "run": s.last_run,
            "first_done": s.first_done, "others_done": s.others_done, "restart": s.restart, "match": s.match,
            "job": job, "blocked": blocked(s)}


def _check(s, action):
    reason = blocked(s)[action]
    if reason:
        raise Refused(reason)


def find(s):
    with s.lock:
        _check(s, "find")
        if s.found is None:
            s.found = report.figures(s, FIRST)


def _start(s, kind, work):
    s.job = {"kind": kind, "running": True, "waiting": False, "progress": {}, "error": ""}
    job = s.job

    def body():
        try:
            if not RUN_LOCK.acquire(blocking=False):
                job["waiting"] = True
                RUN_LOCK.acquire()
                job["waiting"] = False
            try:
                if not s.closed.is_set():
                    work(job)
            finally:
                RUN_LOCK.release()
        except Exception as error:  # noqa: BLE001 - the page must say so rather than spin
            job["error"] = f"The run could not finish ({type(error).__name__}). Press Reset sample data."
        finally:
            job["running"] = False

    thread = threading.Thread(target=body, daemon=True)
    thread.start()
    return thread


def _progress(job):
    def update(events):
        job["progress"] = {report.label(name): entry["step"] for name, entry in report.by_host(events).items()}

    return update


def try_fix(s, rule):
    if rule not in RULES:
        raise Refused("Unknown rule.")
    with s.lock:
        _check(s, "tryout")

        def work(job):
            before = report.state_of(s)
            result = runner.play(s.root, ORDER, rule, check=True, on_events=_progress(job))
            s.tryout = report.tryout(rule, result)
            s.tryout["when"] = "after server 3 was fixed" if s.first_done else "before anything was changed"
            if rule == SAFE_RULE and s.tryout["safe"] and not s.first_done:
                s.baseline = report.predicted(before, result)

        s.tryout = None
        return _start(s, "tryout", work)


def fix(s, which, break_off=False):
    names = {"first": [FIRST], "others": OTHERS, "again": ORDER}[which]
    with s.lock:
        _check(s, which)
        rule = SAFE_RULE

        def work(job):
            before = report.state_of(s)
            result = runner.play(s.root, names, rule, break_after="stop" if break_off else None,
                                 on_events=_progress(job))
            now = report.state_of(s)
            gone = {n: [p.split("/")[0] for p in before[n]["programs"]
                        if p.endswith("/indexer") and p not in now[n]["programs"]] for n in names}
            s.last_run, kept = report.run(which, result, names, gone)
            s.kept.update(kept)
            if result["code"] == 0:
                s.first_done = s.first_done or which == "first"
                if which == "others":
                    s.others_done = True
            if s.others_done and s.baseline:
                now = report.state_of(s)
                s.match = {"same": sum(now[n] == s.baseline[n] for n in now), "of": len(now)}

        return _start(s, which, work)


def start_again(s):
    """Do what happened last time: the folder gets a new name and is started again."""
    with s.lock:
        _check(s, "restart")
        server = s.server(FIRST)
        named = next(f for f in host.compose_folders(server) if f["name_line"])
        number = (s.restart or {}).get("number", 1) + 1
        folder = server / f"{world.NEW_FOLDER}-{number}"
        (server / named["folder"]).rename(folder)
        compose.up(server, folder, beat=s.beat, spawn=s.spawn)
        with_name = [p["project"] for p in host.programs(server) if p["service"] == "indexer"]
        s.restart = {"number": number, "folder": folder.name, "was": named["folder"], "with_name": with_name,
                     "without_name": _without_name(s, number)}


def _without_name(s, number):
    """The same two starts on a scratch server whose file has no name line."""
    trial = s.root / "trial"
    shutil.rmtree(trial, ignore_errors=True)
    trial.mkdir()
    (trial / "server.json").write_text((s.server(FIRST) / "server.json").read_text())
    first = world.write(trial / world.NEW_FOLDER, world.compose_file())
    try:
        compose.up(trial, first, beat=s.beat, spawn=s.spawn)
        second = first.rename(trial / f"{world.NEW_FOLDER}-{number}")
        compose.up(trial, second, beat=s.beat, spawn=s.spawn)
        return [p["project"] for p in host.programs(trial)]
    finally:
        for program in host.programs(trial):
            host.stop(trial, program["project"], program["service"])
        shutil.rmtree(trial, ignore_errors=True)
