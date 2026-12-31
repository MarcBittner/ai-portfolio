"""Prove each check on the history, then run the proven ones against a change."""

import json
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import BoundedSemaphore

from .history import git
from .incidents import CANDIDATES, SUITE

RUNNER = Path(__file__).with_name("runner.py")
TIME_LIMIT = 10
# One small container serves every visitor, so only a few child processes may run at once.
SLOTS = BoundedSemaphore(3)


def child(args, cwd):
    with SLOTS:
        return subprocess.run([sys.executable, "-I", *args], check=False, cwd=cwd, capture_output=True, text=True,
                              timeout=TIME_LIMIT)


def run_check(tree, name):
    try:
        done = child([str(RUNNER), str(tree), name], tree)
        return json.loads(done.stdout.rsplit("\n@@", 1)[1])
    except subprocess.TimeoutExpired:
        got = f"no answer after {TIME_LIMIT} seconds"
    except (IndexError, ValueError):
        got = "the process stopped without an answer"
    return {"status": "error", "expected": "the check runs to the end", "got": got}


def run_own_tests(tree):
    try:
        done = child(["-m", "pytest", "-q", "-p", "no:cacheprovider", "tests"], tree)
    except subprocess.TimeoutExpired:
        return {"passed": False, "summary": f"no answer after {TIME_LIMIT} seconds"}
    lines = done.stdout.strip().splitlines()
    summary = re.sub(r" in [\d.]+s.*", "", lines[-1].strip("= ")) if lines else "no tests ran"
    return {"passed": done.returncode == 0, "summary": summary}


def prove(history, incident):
    """A check counts only if it fails where the incident was caused and passes where it was repaired."""
    broke_tree, fixed_tree = history.trees[incident.tag]
    broke, fixed = run_check(broke_tree, incident.check), run_check(fixed_tree, incident.check)
    reason = None
    if broke["status"] == "passed":
        reason = "It also passes on the commit that caused the incident, so it would not have caught it."
    elif broke["status"] != "failed":
        reason = "It could not run on the commit that caused the incident."
    elif fixed["status"] != "passed":
        reason = "It does not pass on the commit that repaired the incident."
    broke_commit, fixed_commit = history.commits[incident.tag]
    return {"date": incident.date, "title": incident.title, "rule": incident.rule, "counts": reason is None,
            "reason": reason, "lastWeek": incident.last_week,
            "broke": {**broke, **broke_commit}, "fixed": {**fixed, **fixed_commit}}


class Change:
    """A copy of the shop with a diff applied, kept in a temporary folder."""

    def __init__(self, history, diff):
        self.tmp = Path(tempfile.mkdtemp(dir=history.work))
        self.tree = self.tmp / "tree"
        git("clone", "-q", str(history.repo), str(self.tree))
        git("-C", str(self.tree), "apply", "--index", "-", input=diff.encode())

    def blocks(self):
        """The change outside its tests, as separate blocks of neighbouring lines that can be undone."""
        text = git("-C", str(self.tree), "diff", "--cached", "-U0", "--no-renames", "--", ".", ":(exclude)tests")
        found = []
        for part in re.split(r"(?m)^(?=diff --git )", text):
            header, *hunks = re.split(r"(?m)^(?=@@ )", part)
            path = re.search(r"(?m)^\+\+\+ b/(.+)$", header)
            if not path:
                continue
            for hunk in hunks:
                start = int(re.match(r"@@ -\S+ \+(\d+)", hunk).group(1))
                body = hunk.rstrip("\n").split("\n")[1:]
                old = int(re.match(r"@@ -(\d+)", hunk).group(1))
                found.append({"file": path.group(1), "line": start, "oldLine": old, "header": header, "hunk": hunk,
                              "added": [x[1:] for x in body if x.startswith("+")],
                              "removed": [x[1:] for x in body if x.startswith("-")]})
        return found

    def undo(self, blocks, check):
        """Does the check pass with these blocks taken out of the change? The tree is put back afterwards."""
        patch = "".join(b["header"] + "".join(x["hunk"] for x in blocks if x["header"] == b["header"])
                        for i, b in enumerate(blocks) if b["header"] not in [x["header"] for x in blocks[:i]]).encode()
        try:
            git("-C", str(self.tree), "apply", "-R", "--unidiff-zero", "-", input=patch)
        except subprocess.CalledProcessError:
            return False
        try:
            return run_check(self.tree, check)["status"] == "passed"
        finally:
            git("-C", str(self.tree), "apply", "--unidiff-zero", "-", input=patch)

    def culprits(self, check):
        """A smallest set of blocks that, taken out together, makes the failing check pass again."""
        needed = self.blocks()
        if not needed or not self.undo(needed, check):
            return []
        for block in list(needed):
            rest = [b for b in needed if b is not block]
            if rest and self.undo(rest, check):
                needed = rest
        needed.sort(key=lambda b: not b["added"])
        return [{k: b[k] for k in ("file", "line", "oldLine", "added", "removed")} for b in needed]

    def close(self):
        shutil.rmtree(self.tmp, ignore_errors=True)


def gate(history, diff, last_week):
    suite = [i for i in SUITE if last_week or not i.last_week]
    with ThreadPoolExecutor(3) as pool:
        proofs = list(pool.map(lambda i: prove(history, i), [*suite, *CANDIDATES]))
        counted = [(i, p) for i, p in zip([*suite, *CANDIDATES], proofs) if p["counts"]]
        change = Change(history, diff)
        try:
            own = pool.submit(run_own_tests, change.tree)
            runs = list(pool.map(lambda pair: run_check(change.tree, pair[0].check), counted))
            own = own.result()
            stopped = []
            # One at a time: undoing a block edits the tree the checks read.
            for (incident, _), run in zip(counted, runs):
                if run["status"] != "passed":
                    stopped.append({"date": incident.date, "title": incident.title, "customers": incident.customers,
                                    "rule": incident.rule, "expected": run["expected"], "got": run["got"],
                                    "lines": change.culprits(incident.check)})
        finally:
            change.close()
    for (_, proof), run in zip(counted, runs):
        proof["change"] = run["status"]
    return {
        "verdict": "stopped" if stopped else "ready",
        "stopped": stopped,
        "ownTests": own,
        "suite": [p for p in proofs if p["counts"]],
        "thrownOut": [p for p in proofs if not p["counts"]],
        "commits": history.length,
    }
