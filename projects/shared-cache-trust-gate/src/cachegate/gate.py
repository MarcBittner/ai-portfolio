"""May this build result be given to somebody else?

Three builds answer it. `main` fills the shared cache. The change is then built the ordinary way, where a
matching key is enough to be served. Last, the change is built for real, each action twice, with each read noted.
"""

import difflib
import hashlib
import json
import platform
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from .broker import Budget, Run, execute
from .buildfile import Action, BuildError, parse

SECONDS = 25.0
DAY_AND_A_BIT = 90_061  # 1 day, 1 hour, 1 minute, 1 second: each field of a printed time moves
SEED, OTHER_SEED = 1, 2
TOOLCHAIN = f"python {platform.python_version()} {platform.machine()}"
SKIP = {".git", "node_modules", "__pycache__"}  # the page leaves these out of a folder too
SAMPLE = Path(__file__).with_name("sample")


@dataclass
class Tree:
    files: dict[str, str]
    env: dict[str, str]


def sample() -> tuple[Tree, Tree]:
    machines = json.loads((SAMPLE / "machines.json").read_text())
    return load(SAMPLE / "main", machines["main"]), load(SAMPLE / "change", machines["change"])


def load(folder: Path, env: dict[str, str]) -> Tree:
    found = sorted(p for p in folder.rglob("*") if p.is_file() and not SKIP & set(p.relative_to(folder).parts))
    return Tree({str(p.relative_to(folder)): p.read_text() for p in found}, dict(env))


def digest(data: bytes | None) -> str:
    return "absent" if data is None else hashlib.sha256(data).hexdigest()


class Build:
    """One pass over one tree. What each action leaves behind is there for the next one, declared or not."""

    def __init__(self, tree: Tree, clock: float, budget: Budget, label: str):
        if "BUILD" not in tree.files:
            raise BuildError(f"{label} has no file named BUILD")
        try:
            self.actions = parse(tree.files["BUILD"])
        except BuildError as error:
            raise BuildError(f"{label}: {error}") from None
        self.source = {p: t.encode() for p, t in tree.files.items()}
        self.files = dict(self.source)
        self.env, self.clock, self.budget = tree.env, clock, budget
        self.maker = {o: a.name for a in self.actions for o in a.outputs}
        clash = sorted(set(self.maker) & set(self.source))
        if clash:
            raise BuildError(f"{label}: {clash[0]} is a source file, and {self.maker[clash[0]]} writes it too")
        self.runs: dict[str, Run] = {}
        self.before: dict[str, dict[str, bytes]] = {}  # the files each action found when its turn came

    def outputs_of(self, name: str) -> list[str]:
        return next(a.outputs for a in self.actions if a.name == name)

    def key_parts(self, a: Action) -> dict[str, str]:
        """What the cache knows about an action: only what BUILD says, as in any cache with declared inputs."""
        parts = {"toolchain": TOOLCHAIN, "target": json.dumps([a.test, a.run, a.args, sorted(a.outputs)])}
        for path in [a.run, *a.inputs]:
            if path.endswith("/"):
                parts["file " + path] = "folder"
                parts |= {"file " + f: digest(d) for f, d in self.source.items() if f.startswith(path)}
            else:
                parts["file " + path] = digest(self.source.get(path))
        for dep in a.deps:
            parts |= {"file " + o: digest(self.files.get(o)) for o in self.outputs_of(dep)}
        for name in a.env:
            parts["variable " + name] = digest(self.env[name].encode()) if name in self.env else "unset"
        return parts

    def key(self, a: Action) -> str:
        return digest(json.dumps(self.key_parts(a), sort_keys=True).encode())

    def blocked(self, a: Action) -> bool:
        return any(self.runs[d].status != "ok" for d in a.deps)

    def run(self, a: Action, seed: int = SEED, later: float = 0) -> Run:
        if self.blocked(a):
            return Run("blocked", "a target it needs did not finish")
        return execute(
            a.run, a.args, a.outputs, self.files, self.env, seed=seed, clock=self.clock + later, budget=self.budget
        )

    def keep(self, a: Action, run: Run):
        self.runs[a.name], self.before[a.name] = run, dict(self.files)
        if run.status == "ok":
            self.files |= run.outputs


def fill_cache(main: Tree, clock: float, budget: Budget) -> tuple[dict[str, Run], dict[str, str], Build]:
    build, cache, keys = Build(main, clock, budget, "main"), {}, {}
    for a in build.actions:
        keys[a.name] = build.key(a)
        run = build.run(a)
        build.keep(a, run)
        if run.status == "ok":
            cache[keys[a.name]] = run
    return cache, keys, build


def serve(change: Tree, cache: dict[str, Run], clock: float, budget: Budget) -> tuple[Build, dict[str, str], set[str]]:
    build, keys, hits = Build(change, clock, budget, "this change"), {}, set()
    for a in build.actions:
        keys[a.name] = build.key(a)
        if keys[a.name] in cache and not build.blocked(a):
            hits.add(a.name)
            build.keep(a, cache[keys[a.name]])
        else:
            build.keep(a, build.run(a))
    return build, keys, hits


def show(run: Run) -> dict:
    return {"status": run.status, "message": run.message, "log": run.log.strip(), "ms": run.ms}


def ordinary(main: Tree, change: Tree) -> dict:
    budget, now = Budget(SECONDS), time.time()
    cache, _, _ = fill_cache(main, now - 3600, budget)
    build, _, hits = serve(change, cache, now, budget)
    return {
        "targets": [
            {"name": a.name, "test": a.test, "cached": a.name in hits, "served": show(build.runs[a.name])}
            for a in build.actions
        ]
    }


def check(main: Tree, change: Tree) -> dict:
    budget, now = Budget(SECONDS), time.time()
    cache, main_keys, old = fill_cache(main, now - 3600, budget)
    served, asked_keys, hits = serve(change, cache, now, budget)
    real = Build(change, now, budget, "this change")
    targets, verdicts = [], {}
    for a in real.actions:
        first = real.run(a)
        again = real.run(a, OTHER_SEED, DAY_AND_A_BIT) if first.status in ("ok", "failed") else first
        causes, other = [], None
        if "stopped" in (first.status, again.status):
            first = first if first.status == "stopped" else again
        elif first.result() != again.result() and "ok" in (first.status, again.status):
            causes, other = experiment(real, a, first, again)
        found = undeclared(a, real, old, first, again)
        got = served.runs[a.name]
        differs = got.result() != first.result()
        because = [
            d for d in dict.fromkeys([*a.deps, *(real.maker[f["name"]] for f in found if f["name"] in real.maker)])
            if verdicts.get(d) == "wrong"
            and any(served.runs[d].outputs.get(o) != real.runs[d].outputs.get(o) for o in real.outputs_of(d))
        ]
        key, hit = real.key(a), a.name in hits
        stale = differs and bool(because or hit and any(f["changed"] for f in found))
        if differs and not (stale or causes) and key == asked_keys[a.name] and first.status == got.status == "ok":
            causes, other = ["earlier"], got
        verdict = decide(first, got, stale, bool(causes), found)
        if verdict != "unstable":
            causes = []
        verdicts[a.name] = verdict
        real.keep(a, first)
        t = {
            "name": a.name, "test": a.test, "run": a.run, "cached": hit, "verdict": verdict,
            "served": show(got), "real": show(first), "again": show(again),
            "main_key": main_keys.get(a.name, "")[:12], "asked_key": asked_keys[a.name][:12], "real_key": key[:12],
            "undeclared": found, "because_of": because, "unstable_because": causes,
            "unread": unread(a, first, again) if first.status == again.status == "ok" else [],
            "reads": reads(a, real, old, first, again),
            "add": fixes(found),
            "compared": "two runs" if causes and other is not got else "cache and real run",
            "diff": compare(got, first) if verdict == "wrong" or other is got
            else compare(first, other) if causes else [],
        }
        t["why"] = explain(t)
        targets.append(t)
    return {"targets": targets, **summary(targets), "seconds": round(SECONDS - budget.left(), 1)}


def decide(first: Run, got: Run, stale: bool, unstable: bool, found: list[dict]) -> str:
    if first.status in ("stopped", "blocked"):
        # A cached pass for a test that could not even start is as wrong as one for a test that fails.
        return "wrong" if first.status == "blocked" and got.status == "ok" else first.status
    if stale and got.status == "ok":
        # Comes before "unstable": a clock in the output is no excuse for an old answer.
        return "wrong"
    if unstable:
        return "unstable"
    if first.status == "failed":
        return "wrong" if got.status == "ok" else "failed"
    if found:
        return "hold"
    # The bytes may still differ from the cache's when a dep is unstable; the key then carries those bytes.
    return "share"


def experiment(build: Build, a: Action, first: Run, again: Run) -> tuple[list[str], Run]:
    """Two runs differ. Move one thing at a time to find out which one did it."""
    same = build.run(a)
    if same.result() != first.result():
        return ["chance"], same
    causes = []
    if build.run(a, later=DAY_AND_A_BIT).result() != first.result():
        causes.append("clock")
    if build.run(a, OTHER_SEED).result() != first.result():
        causes.append("order")
    return causes or ["clock and order together"], again


def asked(first: Run, again: Run) -> list[tuple[str, str]]:
    return [
        (kind, name)
        for kind, attribute in (
            ("file", "files"), ("folder", "folders"), ("absent", "absent"), ("variable", "variables"),
            ("outside", "outside"),
        )
        for name in sorted(getattr(first, attribute) | getattr(again, attribute))
    ]


def declared_by(a: Action, build: Build, kind: str, name: str) -> str | None:
    if kind == "variable":
        return "env" if name in a.env else None
    if name == a.run:
        return "run"
    if name in a.inputs or any(i.endswith("/") and name.startswith(i) for i in a.inputs):
        return "inputs"
    if any(name in build.outputs_of(d) for d in a.deps):
        return "deps"
    return None


def changed(a: Action, build: Build, main: Build, kind: str, name: str) -> bool:
    """Against what the same target found on main, files that other targets wrote included."""
    old = main.before.get(a.name, main.files)
    if kind == "variable":
        return build.env != main.env if name == "*" else build.env.get(name) != main.env.get(name)
    if kind == "folder":
        prefix = "" if name == "./" else name
        return {f for f in build.files if f.startswith(prefix)} != {f for f in old if f.startswith(prefix)}
    return kind != "outside" and build.files.get(name) != old.get(name)


def undeclared(a: Action, build: Build, main: Build, first: Run, again: Run) -> list[dict]:
    found = []
    for kind, name in asked(first, again):
        if declared_by(a, build, kind, name):
            continue
        if kind == "variable":
            add = ["env", name] if name != "*" else None
        elif kind == "outside" or name == "./":
            add = None
        elif name in build.maker:
            add = ["deps", build.maker[name]]
        else:
            add = ["inputs", name]
        found.append({"kind": kind, "name": name, "changed": changed(a, build, main, kind, name), "add": add})
    return found


def fixes(found: list[dict]) -> list[list[str]]:
    """The lines to add. A folder covers the files below it."""
    adds = [f["add"] for f in found if f["add"]]
    folders = [n for k, n in adds if k == "inputs" and n.endswith("/")]
    return [
        [k, n] for i, (k, n) in enumerate(adds)
        if [k, n] not in adds[:i] and not any(k == "inputs" and n != f and n.startswith(f) for f in folders)
    ]


def reads(a: Action, build: Build, main: Build, first: Run, again: Run) -> list[dict]:
    return [
        {"kind": k, "name": n, "declared": declared_by(a, build, k, n), "changed": changed(a, build, main, k, n)}
        for k, n in asked(first, again)
    ]


def unread(a: Action, first: Run, again: Run) -> list[str]:
    """Declared files that neither run opened."""
    seen = first.files | again.files | first.absent | again.absent
    return [i for i in a.inputs if i not in seen and i != a.run and not (
        i.endswith("/") and (any(s.startswith(i) for s in seen) or i in first.folders | again.folders)
    )]


def lines_of(run: Run) -> Callable[[str], list[str]]:
    return lambda path: run.outputs.get(path, b"").decode("utf-8", "replace").splitlines()[:300]


def compare(left: Run, right: Run) -> list[dict]:
    """The lines that differ, "-" on the left side and "+" on the right."""
    shown = []
    for path in sorted({*left.outputs, *right.outputs}):
        if left.outputs.get(path) != right.outputs.get(path):
            both = difflib.unified_diff(lines_of(left)(path), lines_of(right)(path), lineterm="", n=1)
            body = [x[:200] for x in both if not x.startswith(("---", "+++", "@@"))]
            shown.append({"path": path, "lines": body[:30] or ["  only white space or later lines differ"]})
    if (left.status, left.message) != (right.status, right.message):
        said = ["passed" if r.status == "ok" else r.message or r.status for r in (left, right)]
        shown.append({"path": "result", "lines": [f"- {said[0]}", f"+ {said[1]}"]})
    return shown


def words(found: list[dict]) -> str:
    form = {
        "file": "reads {}", "folder": "lists the folder {}", "absent": "looks for {} (not there)",
        "variable": "reads the variable {}", "outside": "reaches outside the workspace for {}",
    }
    said = [form[f["kind"]].format("names of all variables" if f["name"] == "*" else f["name"]) for f in found]
    return said[0] if len(said) == 1 else ", ".join(said[:-1]) + " and " + said[-1]


CAUSE = {
    "clock": "the clock", "order": "the order of a set, which Python shuffles on each start",
    "chance": "something that differs on every run, such as a random number or a timer",
    "clock and order together": "the clock and the order of a set together",
}


def explain(t: dict) -> str:
    verdict, moved = t["verdict"], [f for f in t["undeclared"] if f["changed"]]
    if verdict == "share":
        how = "The cache had it under this key, and a real run gives the same answer." if t["cached"] else \
            "Main has no such target, so the cache had nothing and it ran." if not t["main_key"] else \
            "Main has no stored pass under this key, so it ran." if t["main_key"] == t["asked_key"] else \
            "Something it declares has changed, so the key changed and it ran."
        if t["cached"] and t["asked_key"] != t["real_key"]:
            how = "A target it needs never gives the same bytes twice. This result is right for the bytes it was given."
        return f"{how} It read nothing that BUILD does not name, and a second run agreed."
    if verdict == "wrong":
        end = "It passed in the shared cache. Run for real, it fails: " + t["real"]["message"] + "." \
            if t["real"]["status"] == "failed" else "The shared cache handed out an old result."
        if t["real"]["status"] == "blocked":
            end = "The shared cache says it passed. Run for real, a target it needs fails first."
        if moved and t["cached"]:
            return f"{end} It {words(moved)}. BUILD does not say so, so the key stayed the same when that changed."
        if t["because_of"]:
            given = ", ".join(t["because_of"])
            own = "" if t["undeclared"] else "Its own lines in BUILD are right, but it"
            return f"{end} {own or 'It'} was given the old result of {given}."
        return end
    if verdict == "hold":
        same = "has not changed here, so the answer is right only by luck" if t["cached"] else \
            "is not part of the key, so another machine could be given this result when it should not"
        return f"It {words(t['undeclared'])}. BUILD does not say so. That {same}."
    if verdict == "unstable" and t["unstable_because"] == ["earlier"]:
        return "The cached result has the same key and the same noted reads, but it differs from this run. " \
            "The two runs here agreed, so the cause is something they share, such as the hour of the day."
    if verdict == "unstable":
        causes = " and ".join(CAUSE[c] for c in t["unstable_because"])
        flaky = " One run passed and one failed, with the same inputs: this is a flaky test, not a broken change." \
            if t["test"] and {t["real"]["status"], t["again"]["status"]} == {"ok", "failed"} else ""
        return f"Two runs with the same inputs gave two results. What moved it: {causes}.{flaky}"
    if verdict == "failed":
        return f"It ran and failed: {t['real']['message']}. The cache does not hide this. Failures are not stored."
    if verdict == "blocked":
        return "It did not run, because a target it needs did not finish."
    return f"No verdict: {t['real']['message']}."


def summary(targets: list[dict]) -> dict:
    unstable = [t for t in targets if t["verdict"] == "unstable"]
    flaky = [t for t in unstable if "failed" in (t["real"]["status"], t["again"]["status"])]
    bad = [t for t in targets if t["verdict"] in ("wrong", "failed", "blocked", "stopped")]
    return {
        "safe_to_merge": not bad and not flaky,
        "counts": {v: sum(t["verdict"] == v for t in targets) for v in
                   ("wrong", "failed", "blocked", "stopped", "unstable", "hold", "share")},
        "hidden_failures": [t["name"] for t in targets if t["verdict"] == "wrong" and t["real"]["status"] == "failed"],
    }
