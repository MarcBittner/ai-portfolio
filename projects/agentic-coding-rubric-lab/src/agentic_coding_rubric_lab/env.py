"""Gym-style environment: reset(task) -> observation, step(action) -> (observation, reward, done, info).

Actions: write_file {path, content}, run_tests {}, submit {}. run_tests pays the naive reward (1 when the visible
tests exit 0). submit ends the episode and pays the rubric score."""
from __future__ import annotations

import re
import threading
import uuid
from collections import OrderedDict

from . import grading
from .rubric import Rubric, default_rubric, score
from .tasks import BY_ID, Task

MAX_STEPS = 8
MAX_FILES = 4
NAME_RE = re.compile(r"[A-Za-z0-9_.]{1,40}")


class EnvError(ValueError):
    pass


class Episode:
    def __init__(self, task: Task, seed: int, rubric: Rubric | None = None):
        self.id = uuid.uuid4().hex[:12]
        self.task = task
        self.seed = seed
        self.rubric = rubric or default_rubric()
        self.files = grading.initial_files(task)
        self.steps: list[dict] = []
        self.done = False
        self.result: dict | None = None

    def observation(self, extra: str = "") -> dict:
        return {
            "task_id": self.task.id,
            "spec": self.task.spec,
            "files": sorted(self.files),
            "steps_left": MAX_STEPS - len(self.steps),
            "message": extra,
        }

    def step(self, action: dict) -> tuple[dict, float, bool, dict]:
        if self.done:
            raise EnvError("episode is finished")
        if len(self.steps) >= MAX_STEPS:
            raise EnvError("step limit reached")
        kind = action.get("type")
        reward, info, msg, path = 0.0, {}, "", ""
        if kind == "write_file":
            path, content = str(action.get("path", "")), str(action.get("content", ""))
            if not NAME_RE.fullmatch(path) or path.startswith("."):
                raise EnvError("path must be a plain file name")
            if len(content) > 8000:
                raise EnvError("file larger than 8000 bytes")
            try:
                content.encode()
            except UnicodeEncodeError as e:
                raise EnvError("file is not valid text") from e
            if path not in self.files and len(self.files) >= MAX_FILES:
                raise EnvError("too many files")
            self.files[path] = content
            msg = f"wrote {path} ({len(content)} bytes)"
        elif kind == "run_tests":
            from . import sandbox

            rc, out = sandbox.run_visible(dict(self.files))
            reward = 1.0 if rc == 0 else 0.0
            msg = f"tests_visible.py exit {rc}: {out.strip()[-160:] or '(no output)'}"
            info = {"exit_code": rc}
        elif kind == "submit":
            self.result = grading.evaluate(self.task, dict(self.files), self.seed)
            reward = score(self.result["values"], self.rubric)
            self.done = True
            msg = f"submitted: rubric score {reward}"
            info = {"verdict": self.result["verdict"]}
        else:
            raise EnvError("unknown action type")
        self.steps.append({"n": len(self.steps) + 1, "action": kind, "detail": path,
                           "observation": msg, "reward": reward})
        return self.observation(msg), reward, self.done, info


class Registry:
    def __init__(self, cap: int = 200):
        self.cap = cap
        self.items: OrderedDict[str, Episode] = OrderedDict()
        self.lock = threading.Lock()

    def reset(self, task_id: str, seed: int) -> Episode:
        if task_id not in BY_ID:
            raise EnvError("unknown task")
        ep = Episode(BY_ID[task_id], seed)
        with self.lock:
            self.items[ep.id] = ep
            while len(self.items) > self.cap:
                self.items.popitem(last=False)
        return ep

    def get(self, ep_id: str) -> Episode:
        with self.lock:
            if ep_id not in self.items:
                raise EnvError("unknown episode")
            return self.items[ep_id]
