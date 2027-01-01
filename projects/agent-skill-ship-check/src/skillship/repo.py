"""The small repository, kept in real git, and the checks run on a tree of it."""

import builtins
import os
import subprocess
import tempfile
import threading
import types
from functools import lru_cache
from pathlib import Path

from .tasks import TASKS

SOURCE = Path(__file__).parent / "sample_repo"


class Repo:
    def __init__(self):
        self.holder = tempfile.TemporaryDirectory(prefix="skillship-")
        self.path = Path(self.holder.name)
        self.env = {"PATH": os.environ["PATH"], "HOME": str(self.path), "GIT_CONFIG_NOSYSTEM": "1",
                    "GIT_AUTHOR_NAME": "sample", "GIT_AUTHOR_EMAIL": "sample@example.invalid",
                    "GIT_COMMITTER_NAME": "sample", "GIT_COMMITTER_EMAIL": "sample@example.invalid",
                    "GIT_AUTHOR_DATE": "2000-01-01T00:00:00Z", "GIT_COMMITTER_DATE": "2000-01-01T00:00:00Z"}
        self.lock = threading.Lock()
        self.git("init", "-q")
        self.base = self._commit_folder(SOURCE / "base", "the parcel service as the tasks found it")
        self.later = []
        for folder in sorted((SOURCE / "later").iterdir(), key=lambda p: int(p.name.split("-")[0])):
            self.head = self._commit_folder(folder, folder.name.split("-", 1)[1].replace("-", " "))
            self.later.append(folder.name.split("-", 1)[1].replace("-", " "))

    def git(self, *args, stdin=None, env=None, check=True):
        done = subprocess.run(["git", *args], cwd=self.path, env={**self.env, **(env or {})}, input=stdin,
                              capture_output=True, check=False)
        if check and done.returncode:
            raise RuntimeError(done.stderr.decode())
        return done.stdout.decode()

    def _commit_folder(self, folder, message):
        for source in sorted(folder.rglob("*")):
            if source.is_file() and "__pycache__" not in source.parts:
                target = self.path / source.relative_to(folder)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(source.read_bytes())
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)
        return self.git("rev-parse", "HEAD").strip()

    def commit_change(self, files):
        """A commit on top of the base with these files, without touching the working folder."""
        with self.lock:
            return self._commit_change(files)

    def _commit_change(self, files):
        index = {"GIT_INDEX_FILE": str(self.path / ".git" / "change-index")}
        self.git("read-tree", self.base, env=index)
        for path, text in files.items():
            blob = self.git("hash-object", "-w", "--stdin", stdin=text.encode()).strip()
            self.git("update-index", "--add", "--cacheinfo", f"100644,{blob},{path}", env=index)
        tree = self.git("write-tree", env=index).strip()
        return self.git("commit-tree", tree, "-p", self.base, "-m", "task").strip()

    def merge_later(self, change):
        """git's own three-way merge of the later commits and the change. None on a conflict."""
        done = subprocess.run(["git", "merge-tree", "--write-tree", self.head, change], cwd=self.path,
                              env=self.env, capture_output=True, check=False)
        return done.stdout.decode().split()[0] if done.returncode == 0 else None

    def files(self, tree):
        names = self.git("ls-tree", "-r", "--name-only", tree).split()
        out = subprocess.run(["git", "cat-file", "--batch"], cwd=self.path, env=self.env, check=True,
                             input="".join(f"{tree}:{n}\n" for n in names).encode(), capture_output=True).stdout
        files, at = {}, 0
        for name in names:
            end = out.index(b"\n", at)
            size = int(out[at:end].split()[2])
            files[name] = out[end + 1:end + 1 + size].decode()
            at = end + size + 2
        return files


@lru_cache(maxsize=1)
def repo():
    return Repo()


def load(files):
    """Import modules from a dict of files. Only files of this project's sample repository reach this."""
    loaded = {}

    def module(name):
        if name not in loaded:
            path = name.replace(".", "/")
            path = f"{path}.py" if f"{path}.py" in files else f"{path}/__init__.py"
            new = loaded[name] = types.ModuleType(name)
            new.__dict__["__builtins__"] = {**vars(builtins), "__import__": importer}
            exec(compile(files.get(path, ""), path, "exec"), new.__dict__)  # noqa: S102 - no visitor text gets here
        return loaded[name]

    def importer(name, globals=None, locals=None, fromlist=(), level=0):
        if name.split(".")[0] not in ("parcel", "checks"):
            return __import__(name, globals, locals, fromlist, level)
        package = module(name)
        for item in fromlist or ():
            if f"{name.replace('.', '/')}/{item}.py" in files:
                setattr(package, item, module(f"{name}.{item}"))
        return package

    return module


def outcome(function, args):
    try:
        return function(*args)
    except ValueError:
        return ValueError


def run_checks(files, task, every_check=False):
    """'' when the checks pass, otherwise what failed. `every_check` ignores the skip list."""
    module = load(files)
    try:
        if task.name in module("checks.skip_list").SKIP and not every_check:
            return ""
        quote = module(f"parcel.quotes.{task.name}").quote
        shared = {m: module(f"parcel.{m}") for m in ("rates", "surcharges", "tax", "units", "zones")}
        expected = eval(f"lambda {task.kind.args}: {task.kind.shared.format(k=task.k)}", shared)
        for args in task.kind.inputs:
            want, got = outcome(expected, args), outcome(quote, args)
            if want != got:
                want, got = ("ValueError" if v is ValueError else v for v in (want, got))
                return f"{task.name}{args}: expected {want}, got {got}"
        module("checks.contract").contract(task.name, quote, task.kind.bad)
    except (AssertionError, ValueError) as failed:
        return str(failed)
    return ""


__all__ = ["TASKS", "load", "repo", "run_checks"]
