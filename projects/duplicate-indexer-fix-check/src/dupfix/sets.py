"""One set of six servers for each visitor: its folders, its programs and the apps that ask them."""

import os
import secrets
import shutil
import signal
import subprocess
import tempfile
import threading
import time
from pathlib import Path

from . import compose, host, world

MAX_SETS = 3
IDLE_SECONDS = 600
UNTOUCHED_SECONDS = 30


class ServerSet:
    def __init__(self, layout=None):
        self.root = Path(tempfile.mkdtemp(prefix="dupfix-"))
        self.beat = self.root / "beat"
        self.beat.touch()
        self.processes = []
        self.closed = threading.Event()
        self.lock = threading.Lock()  # one action at a time on this set
        self.used = time.monotonic()
        self.thread = None
        # What the visitor has done so far.
        self.found = None
        self.tryout = None
        self.baseline = None
        self.last_run = None
        self.kept = {}
        self.first_done = self.others_done = False
        self.restart = None
        self.match = None
        self.job = None
        try:
            asked = world.build(self.root, layout, beat=self.beat, spawn=self.spawn)
            self.apps = self._addresses(asked)
        except BaseException:
            self.close()
            raise
        self.thread = threading.Thread(target=self._load, daemon=True)
        self.thread.start()
        time.sleep(0.5)  # the first requests arrive before anything is read

    def spawn(self, command):
        if self.closed.is_set():
            raise RuntimeError("this set has ended")
        process = compose.spawn_detached(command)
        self.processes.append(process)
        return process

    def server(self, name):
        return self.root / name

    def _addresses(self, asked):
        """The ports the apps were given. They keep asking these, whatever happens to the servers."""
        ports = []
        for name, projects in asked.items():
            ports += [p["port"] for p in host.programs(self.server(name))
                      if p["project"] in projects and p["service"] == "indexer"]
        return ports

    def _load(self):
        block = 0
        while not self.closed.wait(0.2):
            block = block % world.HEAD + 1
            for port in self.apps:
                try:
                    host.ask(port, f"block {world.HEAD - block % 100}", timeout=0.5)
                except OSError:
                    pass
            for process in list(self.processes):
                process.poll()  # collect ended programs
            try:
                os.utime(self.beat)
            except FileNotFoundError:
                return

    def close(self):
        self.closed.set()
        if self.thread:
            self.thread.join(timeout=3)
        for process in self.processes:
            if process.poll() is None:
                process.send_signal(signal.SIGKILL)
        for process in self.processes:
            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                pass
        shutil.rmtree(self.root, ignore_errors=True)


class Sets:
    """At most MAX_SETS at a time; one that nobody uses for IDLE_SECONDS ends."""

    def __init__(self, maximum=MAX_SETS, idle=IDLE_SECONDS, make=ServerSet):
        self.maximum, self.idle, self.make = maximum, idle, make
        self.sets = {}
        self.lock = threading.Lock()

    def get(self, token):
        with self.lock:
            found = self.sets.get(token)
            if found:
                found.used = time.monotonic()
            return found

    def _drop_untouched(self):
        """A set in which nothing was ever pressed is a fresh one: its place can go to somebody else."""
        now = time.monotonic()
        with self.lock:
            waiting = [(s.used, token) for token, s in self.sets.items()
                       if s and s.found is None and s.job is None and now - s.used > UNTOUCHED_SECONDS]
        if waiting:
            self.end(min(waiting)[1])

    def open(self):
        """(token, set), or None when all are taken."""
        self.sweep()
        if len(self.sets) >= self.maximum:
            self._drop_untouched()
        with self.lock:
            if len(self.sets) >= self.maximum:
                return None
            token = secrets.token_urlsafe(18)
            self.sets[token] = None  # hold the place while it is built
        try:
            made = self.make()
        except BaseException:
            with self.lock:
                del self.sets[token]
            raise
        with self.lock:
            self.sets[token] = made
        return token, made

    def end(self, token):
        with self.lock:
            ended = self.sets.pop(token, None)
        if ended:
            ended.close()

    def sweep(self):
        now = time.monotonic()
        with self.lock:
            stale = [t for t, s in self.sets.items()
                     if s and now - s.used > self.idle and not (s.job and s.job["running"])]
        for token in stale:
            self.end(token)

    def close_all(self):
        for token in list(self.sets):
            self.end(token)
