"""One run: a fresh database, three router processes, one process of callers, one real kill.

Every child is ended and waited for in a finally block, and the folder is deleted.
"""

import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from crashdrill import store as S

SRC = str(Path(__file__).resolve().parents[1])
ROUTERS = ("router1", "router2", "router3")
END, SPEED, CRASH_AT, CRASH = 600.0, 30.0, 300.0, "router2"


class Cancelled(Exception):
    pass


def run(calls, interpreters, *, end=END, speed=SPEED, crash_at=CRASH_AT, faults=None, stall=9.0, guards=True,
        router_module="crashdrill.router", path_extra=(), progress=None, cancelled=lambda: False, children=None):
    faults = faults or {}
    folder = tempfile.mkdtemp(prefix="crashdrill-")
    procs = {}
    try:
        db = os.path.join(folder, "queue.db")
        calls_file = os.path.join(folder, "calls.json")
        with open(calls_file, "w") as f:
            json.dump({"calls": calls, "interpreters": interpreters}, f)
        S.create(db, interpreters, guards=guards)
        env = {**os.environ, "PYTHONPATH": os.pathsep.join([SRC, *path_extra]), "PYTHONDONTWRITEBYTECODE": "1"}
        t0 = time.monotonic() + 0.45

        def now():
            return (time.monotonic() - t0) * speed

        common = [db, repr(t0), str(speed), str(end)]
        for name in ROUTERS:
            fault = [faults[name]] if name in faults else []
            procs[name] = subprocess.Popen([sys.executable, "-S", "-m", router_module, *common, name, *fault],
                                           env=env, cwd=folder)
        procs["world"] = subprocess.Popen([sys.executable, "-S", "-m", "crashdrill.world", *common, calls_file],
                                          env=env, cwd=folder)
        if children is not None:
            children.extend(procs.values())
        store = S.Store(db, now)
        ended, wake_at, late, seen = set(), {}, 0.0, time.monotonic()
        next_progress = 0.0
        while now() < end:
            if cancelled():
                raise Cancelled
            if crash_at is not None and now() >= crash_at and CRASH not in ended:
                late = max(late, (now() - crash_at) / speed)
                procs[CRASH].send_signal(signal.SIGKILL)
                _record_kill(store, CRASH, procs[CRASH])
                ended.add(CRASH)
            for name in ROUTERS:
                if name in ended:
                    continue
                pid, status = os.waitpid(procs[name].pid, os.WNOHANG | os.WUNTRACED)
                if not pid:
                    continue
                if os.WIFSTOPPED(status):
                    with store.write():
                        store.log("router_paused", name, note=f"process {pid} stopped")
                    wake_at[name] = now() + stall
                else:
                    procs[name].returncode = os.waitstatus_to_exitcode(status)
                    _record_kill(store, name, procs[name])
                    ended.add(name)
            for name, when in list(wake_at.items()):
                if now() >= when:
                    with store.write():
                        store.log("router_woken", name, note=f"process {procs[name].pid} goes on")
                    procs[name].send_signal(signal.SIGCONT)
                    del wake_at[name]
            if progress and time.monotonic() >= next_progress:
                next_progress = time.monotonic() + 0.4
                progress(store, now())
            before = time.monotonic()
            time.sleep(0.01)
            # A sleep that takes far too long means the machine was busy elsewhere.
            late = max(late, time.monotonic() - before - 0.01, before - seen - 0.5)
            seen = time.monotonic()
        for name, proc in procs.items():
            if name not in ended:
                try:
                    code = proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    code = None
                if code not in (0, -9):
                    raise RuntimeError(f"{name} ended with {code}")
        with store.write():
            store.log("end", "world", t=max(end, now()))
        late = max(late, store.one("SELECT COALESCE(MAX(busy),0) FROM stat WHERE router='world'")[0])
        stats = store.all("SELECT router, t, busy, alive FROM stat WHERE router<>'world' ORDER BY rowid")
        return {"events": store.events(), "stats": stats, "late": round(late, 3)}
    finally:
        for proc in procs.values():
            if proc.returncode is None:
                proc.kill()
                proc.wait()
        shutil.rmtree(folder, ignore_errors=True)


def _record_kill(store, name, proc):
    code = proc.wait()
    with store.write():
        store.log("router_killed", name, note=f"process {proc.pid} ended with code {code}")
