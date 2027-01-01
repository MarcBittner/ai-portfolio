"""The parent's side of one run: answers the locked child, and keeps the list of what it asked for."""

import json
import os
import select
import struct
import subprocess
import sys
import threading
import time
from base64 import b64decode, b64encode
from dataclasses import dataclass, field
from pathlib import Path

RUNNER = Path(__file__).with_name("runner.py")
WALL = 5.0
MAX_FRAME = 1_000_000
MAX_OUTPUT = 256_000
MAX_LOG = 4_000
MAX_ASKS = 4_000
AT_ONCE = threading.BoundedSemaphore(2)  # two children and the server fit in 256 MB


class Budget:
    """Time one visitor's check may take, waiting for others included."""

    def __init__(self, seconds: float):
        self.ends = time.monotonic() + seconds

    def left(self) -> float:
        return max(0.0, self.ends - time.monotonic())


@dataclass
class Run:
    status: str = "ok"  # ok, failed, stopped
    message: str = ""
    log: str = ""
    outputs: dict[str, bytes] = field(default_factory=dict)
    files: set[str] = field(default_factory=set)
    absent: set[str] = field(default_factory=set)
    folders: set[str] = field(default_factory=set)
    variables: set[str] = field(default_factory=set)
    outside: set[str] = field(default_factory=set)
    ms: int = 0

    def result(self):
        """What a cache would store, and what two runs are compared by."""
        return self.status, self.message, self.outputs


def inside(path: str) -> str | None:
    """A workspace path in its one plain form, "" for the root, None when it points outside."""
    path = os.path.normpath(path) if path else "."
    if path == "/workspace" or path.startswith("/workspace/"):
        path = path[len("/workspace/") :] or "."
    if path.startswith(("/", "..")) and (path.startswith("/") or path.split("/")[0] == ".."):
        return None
    return "" if path == "." else path


class Workspace:
    def __init__(self, files: dict[str, bytes], env: dict[str, str], allowed_outputs: list[str], run: Run):
        self.files, self.env, self.allowed, self.run = files, env, allowed_outputs, run

    def is_folder(self, path):
        return path == "" or any(f.startswith(path + "/") for f in [*self.files, *self.run.outputs, *self.allowed])

    def answer(self, ask: dict) -> dict:
        op = ask.get("op")
        if op == "env":
            self.run.variables.add(str(ask["name"])[:200])
            return {"value": self.env.get(ask["name"])}
        if op == "environ":
            self.run.variables.add("*")
            return {"names": sorted(self.env)}
        if op == "module":
            return self.module(str(ask["name"]))
        path = inside(str(ask["path"]))
        if path is None or "\0" in path:
            self.run.outside.add(str(ask["path"])[:200])
            return {"error": "outside", "errno": 13, "why": "outside the workspace, which does not exist here"}
        return getattr(self, {"read": "read", "stat": "stat", "list": "list", "claim": "claim", "write": "write"}[op])(
            path, ask
        )

    def look(self, path) -> bytes | None:
        if path in self.run.outputs:
            return self.run.outputs[path]
        if path in self.files:
            self.run.files.add(path)
            return self.files[path]
        return None

    def missing(self, path):
        if path not in self.allowed:
            self.run.absent.add(path)
        return {"error": "missing", "errno": 2, "why": "No such file in the workspace"}

    def read(self, path, _):
        data = self.look(path)
        if data is not None:
            return {"data": b64encode(data).decode()}
        if self.is_folder(path):
            return {"error": "folder", "errno": 21, "why": "Is a directory"}
        return self.missing(path)

    def stat(self, path, _):
        data = self.look(path)
        if data is not None:
            return {"folder": False, "size": len(data)}
        if self.is_folder(path):
            if path and not any(o.startswith(path + "/") for o in self.allowed):
                self.run.folders.add(path + "/")
            return {"folder": True, "size": 0}
        return self.missing(path)

    def list(self, path, _):
        prefix = path + "/" if path else ""
        if path in self.files:
            return {"error": "file", "errno": 20, "why": "Not a directory"}
        if not self.is_folder(path):
            return self.missing(path)
        self.run.folders.add(prefix or "./")
        names: dict[str, bool] = {}
        for f in [*self.files, *self.run.outputs]:
            if f.startswith(prefix):
                head, _, rest = f[len(prefix) :].partition("/")
                names[head] = bool(rest)
        return {"entries": sorted(names.items())}

    def module(self, name):
        base = name.replace(".", "/")
        for path, package in ((f"{base}/__init__.py", True), (f"{base}.py", False)):
            if path in self.files:
                self.run.files.add(path)
                return {"path": path, "package": package, "data": b64encode(self.files[path]).decode()}
        if self.is_folder(base):
            return {"path": f"{base}/", "package": True, "data": ""}
        self.run.absent.add(f"{base}.py")
        return {}

    def claim(self, path, _):
        if path not in self.allowed:
            return {"error": "denied", "errno": 13, "why": "not listed in outputs"}
        return {}

    def write(self, path, ask):
        if path not in self.allowed:
            return {"error": "denied", "errno": 13, "why": "not listed in outputs"}
        data = b64decode(ask["data"])
        if sum(map(len, self.run.outputs.values())) + len(data) > MAX_OUTPUT:
            return {"error": "denied", "errno": 27, "why": f"outputs are limited to {MAX_OUTPUT // 1000} kB here"}
        self.run.outputs[path] = data
        return {}


class Stopped(Exception):
    pass


class Pipe:
    def __init__(self, process, deadline):
        self.process, self.deadline, self.buffer = process, deadline, b""

    def wait(self, fd, write=False):
        left = self.deadline - time.monotonic()
        ready = select.select([] if write else [fd], [fd] if write else [], [], max(0, left))
        if left <= 0 or not (ready[1] if write else ready[0]):
            raise Stopped(f"stopped after {WALL:.0f} seconds")

    def send(self, message):
        data = json.dumps(message).encode()
        data = struct.pack(">I", len(data)) + data
        fd = self.process.stdin.fileno()
        while data:
            self.wait(fd, write=True)
            try:
                data = data[os.write(fd, data[:4096]) :]
            except BrokenPipeError:
                raise Stopped("the run ended without an answer (memory or processor limit)") from None

    def receive(self):
        size = None
        while True:
            if size is None and len(self.buffer) >= 4:
                size = struct.unpack(">I", self.buffer[:4])[0]
                if size > MAX_FRAME:
                    raise Stopped("the run wrote something that is not a request")
            if size is not None and len(self.buffer) >= size + 4:
                body, self.buffer = self.buffer[4 : size + 4], self.buffer[size + 4 :]
                return json.loads(body)
            fd = self.process.stdout.fileno()
            self.wait(fd)
            part = os.read(fd, 65536)
            if not part:
                raise Stopped("the run ended without an answer (memory or processor limit)")
            self.buffer += part


def talk(pipe: Pipe, space: Workspace, run: Run):
    for _ in range(MAX_ASKS):
        ask = pipe.receive()
        op = ask["op"]
        if op == "done":
            if ask["failure"]:
                run.status, run.message = "failed", str(ask["failure"])[:1500]
            return
        if op == "unlocked":
            raise Stopped(f"not run: {ask['why']}")
        if op == "log":
            run.log = (run.log + str(ask["text"]))[:MAX_LOG]
            continue
        pipe.send(space.answer(ask))
    raise Stopped(f"stopped after {MAX_ASKS} requests")


def execute(
    script: str, args: list[str], outputs: list[str], files: dict[str, bytes], env: dict[str, str],
    *, seed: int, clock: float, budget: Budget,
) -> Run:
    """Run one action. `files` is everything in the workspace at this moment, declared or not."""
    run = Run()
    if script not in files:
        return Run("failed", f"{script}: no such file in the workspace")
    if not AT_ONCE.acquire(timeout=budget.left()):
        return Run("stopped", "other checks are running; try again in a moment")
    started = time.monotonic()
    process = None
    try:
        if budget.left() <= 0:
            raise Stopped("this check used all of its time")
        process = subprocess.Popen(
            [sys.executable, "-s", "-S", "-P", "-B", str(RUNNER)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0, cwd="/",
            env={"PYTHONHASHSEED": str(seed), "LC_ALL": "C.UTF-8"},
        )
        pipe = Pipe(process, started + min(WALL, budget.left()))
        pipe.send({"run": script, "args": args, "clock": clock, "source": b64encode(files[script]).decode()})
        talk(pipe, Workspace(files, env, outputs, run), run)
        if run.status == "ok":
            lacking = [o for o in outputs if o not in run.outputs]
            if lacking:
                run.status, run.message = "failed", f"did not write {', '.join(lacking)}"
    except Stopped as error:
        run.status, run.message = "stopped", str(error)
    except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
        run.status, run.message = "stopped", "the run wrote something that is not a request"
    finally:
        if process:
            process.kill()
            process.stdin.close()
            process.stdout.close()
            process.wait()
        AT_ONCE.release()
    run.ms = round((time.monotonic() - started) * 1000)
    return run
