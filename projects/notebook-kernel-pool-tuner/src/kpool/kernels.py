"""Per-user ephemeral kernels with a memory limit, a per-cell timeout, an idle reaper and a pool cap."""

import contextlib
import json
import os
import select
import signal
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

CHILD = Path(__file__).with_name("kernel_child.py")


class PoolFull(RuntimeError):
    pass


class Kernel:
    def __init__(self, user: str, mem_mb: int, tmp_root: str):
        self.user, self.mem_mb = user, mem_mb
        self.tmp = tempfile.mkdtemp(prefix="k-", dir=tmp_root)
        t0 = time.perf_counter()
        self.proc = subprocess.Popen([sys.executable, "-I", str(CHILD), str(mem_mb), self.tmp], stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1,
                                     start_new_session=True)
        self.start_ms = round((time.perf_counter() - t0) * 1000)
        self.started = self.last_used = time.time()
        self.cells = 0

    def alive(self) -> bool:
        return self.proc.poll() is None

    def run(self, code: str, timeout: float) -> dict:
        self.cells += 1
        self.last_used = time.time()
        try:
            self.proc.stdin.write(json.dumps({"code": code}) + "\n")
            self.proc.stdin.flush()
        except (BrokenPipeError, OSError):
            return {"status": "killed", "out": "", "err": "kernel process was gone"}
        ready, _, _ = select.select([self.proc.stdout], [], [], timeout)
        self.last_used = time.time()
        if not ready:
            self.kill()
            return {"status": "timeout", "out": "", "err": f"cell exceeded {timeout:g} s; the kernel was killed and its state is gone"}
        line = self.proc.stdout.readline()
        if not line:
            self.kill()
            return {"status": "killed", "out": "", "err": "kernel exited (killed by the memory limit)"}
        r = json.loads(line)
        status = "error" if r["err"] else "ok"
        if r["err"].startswith("MemoryError"):
            status = "oom"
        return {"status": status, "out": r["out"], "err": r["err"]}

    def kill(self) -> None:
        with contextlib.suppress(ProcessLookupError, PermissionError):
            os.killpg(self.proc.pid, signal.SIGKILL)
        with contextlib.suppress(Exception):
            self.proc.wait(timeout=2)
        for stream in (self.proc.stdin, self.proc.stdout):
            with contextlib.suppress(Exception):
                stream.close()
        for f in Path(self.tmp).glob("*"):
            with contextlib.suppress(OSError):
                f.unlink()
        with contextlib.suppress(OSError):
            os.rmdir(self.tmp)


class Pool:
    def __init__(self, max_kernels: int = 5, idle_ttl_s: float = 30, mem_mb: int = 256, cell_timeout_s: float = 3,
                 reap_every_s: float = 1):
        self.max_kernels, self.idle_ttl_s, self.mem_mb, self.cell_timeout_s = max_kernels, idle_ttl_s, mem_mb, cell_timeout_s
        self.kernels: dict[str, Kernel] = {}
        self.events: list[dict] = []
        self.counts = {"started": 0, "reaped": 0, "timeouts": 0, "ooms": 0, "rejected": 0}
        self.lock = threading.RLock()
        self.tmp_root = tempfile.mkdtemp(prefix="kpool-")
        self._stop = threading.Event()
        threading.Thread(target=self._reaper, args=(reap_every_s,), daemon=True).start()

    def log(self, kind: str, user: str, **d) -> None:
        self.events.append({"t": round(time.time(), 1), "kind": kind, "user": user, **d})
        del self.events[:-200]

    def _drop(self, user: str, kind: str, **d) -> None:
        k = self.kernels.pop(user, None)
        if k:
            k.kill()
            self.log(kind, user, pid=k.proc.pid, **d)

    def reap(self, now: float | None = None) -> list[str]:
        now = now or time.time()
        gone = []
        with self.lock:
            for user, k in list(self.kernels.items()):
                if not k.alive():
                    self._drop(user, "died")
                elif now - k.last_used > self.idle_ttl_s:
                    self.counts["reaped"] += 1
                    self._drop(user, "reaped", idle_s=round(now - k.last_used), cells=k.cells)
                    gone.append(user)
        return gone

    def _reaper(self, every: float) -> None:
        while not self._stop.wait(every):
            self.reap()

    def run(self, user: str, code: str) -> dict:
        with self.lock:
            k = self.kernels.get(user)
            fresh = False
            if k and not k.alive():
                self._drop(user, "died")
                k = None
            if not k:
                if len(self.kernels) >= self.max_kernels:
                    self.counts["rejected"] += 1
                    self.log("rejected", user, reason="pool full")
                    raise PoolFull(f"the pool is full ({self.max_kernels} kernels); an idle one is reaped after {self.idle_ttl_s:g} s")
                k = self.kernels[user] = Kernel(user, self.mem_mb, self.tmp_root)
                self.counts["started"] += 1
                self.log("started", user, pid=k.proc.pid, start_ms=k.start_ms, mem_mb=self.mem_mb)
                fresh = True
            r = k.run(code, self.cell_timeout_s)
            if r["status"] == "timeout":
                self.counts["timeouts"] += 1
                self.kernels.pop(user, None)
                self.log("timeout-killed", user, pid=k.proc.pid)
            elif r["status"] == "killed":
                self.kernels.pop(user, None)
                self.log("killed", user, pid=k.proc.pid)
            elif r["status"] == "oom":
                self.counts["ooms"] += 1
                self.log("oom", user, pid=k.proc.pid, mem_mb=self.mem_mb)
            return r | {"fresh_kernel": fresh, "start_ms": k.start_ms if fresh else None, "pid": k.proc.pid}

    def snapshot(self) -> dict:
        now = time.time()
        with self.lock:
            return {"kernels": [{"user": u, "pid": k.proc.pid, "cells": k.cells, "age_s": round(now - k.started),
                                 "idle_s": round(now - k.last_used), "reap_in_s": max(0, round(self.idle_ttl_s - (now - k.last_used)))}
                                for u, k in self.kernels.items()],
                    "limits": {"max_kernels": self.max_kernels, "idle_ttl_s": self.idle_ttl_s, "mem_mb": self.mem_mb,
                               "cell_timeout_s": self.cell_timeout_s},
                    "counts": dict(self.counts), "events": list(self.events[-25:])}

    def close(self) -> None:
        self._stop.set()
        with self.lock:
            for u in list(self.kernels):
                self._drop(u, "closed")
