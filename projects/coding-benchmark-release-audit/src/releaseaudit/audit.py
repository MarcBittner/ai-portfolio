"""Decide which verdicts of a finished benchmark run can be trusted, and what a repair does to the scores."""
import difflib
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import runner
from .stats import claim

BENCH = Path(__file__).with_name("bench")
SEEDS = range(5)
BASE_LABEL = "the original code, not fixed"


class Refused(Exception):
    def __init__(self, message: str, blockers: list[dict] | None = None):
        super().__init__(message)
        self.blockers = blockers or []


class Unknown(Exception):
    pass


def _optional(path: Path) -> dict[str, str]:
    return runner.functions(path.read_text()) if path.exists() else {}


def _load() -> dict[str, dict]:
    tasks = {}
    for spec in json.loads((BENCH / "tasks.json").read_text()):
        folder = BENCH / spec["id"]
        spec["patches"] = {p.stem: p.read_text() for p in sorted((folder / "solutions").glob("*.py"))}
        spec["patches"]["base"] = (folder / "base.py").read_text()
        spec["wrong"] = {"base": BASE_LABEL, **spec["wrong"]}
        spec["tests"] = runner.functions((folder / "tests.py").read_text())
        spec["loosened"], spec["added"] = _optional(folder / "loosened.py"), _optional(folder / "added.py")
        tasks[spec["id"]] = spec
    return tasks


TASKS = _load()
AGENTS = list(next(iter(TASKS.values()))["runs"])


def offers(task: dict) -> list[dict]:
    out = [{"id": f"loosen:{n}", "label": f"Loosen {n}", "effect": "Checks only what the issue asks for. Regrades stored patches."}
           for n in task["loosened"]]
    out += [{"id": f"add:{n}", "label": f"Add {n}", "effect": "Checks a line of the issue that no test covers. Regrades stored patches."}
            for n in task["added"]]
    if "clarification" in task:
        out.append({"id": "state", "label": "State it in the issue",
                    "effect": "Adds the missing line to the issue. Agents never saw it, so all 12 runs become void."})
    if "fix_commit" in task:
        out.append({"id": "seal", "label": "Seal the repository history",
                    "effect": "Removes the fix commit from the environment. All 12 runs become void."})
    out += [{"id": f"drop:{n}", "label": f"Drop {n}", "effect": "Removes the test. Regrades stored patches."}
            for n in task["tests"]]
    return out


def tests_after(task: dict, change: str | None) -> dict[str, str]:
    tests = dict(task["tests"])
    kind, _, name = (change or "").partition(":")
    if kind == "loosen":
        tests[name] = task["loosened"][name]
    elif kind == "add":
        tests[name] = task["added"][name]
    elif kind == "drop":
        del tests[name]
    return tests


def held(change: str | None) -> bool:
    """Runs made with another issue text or another environment cannot be regraded, only repeated."""
    return change in ("state", "seal")


def grade(task: dict, change: str | None, patch: str, seed: int) -> dict[str, dict]:
    return runner.grade(task["patches"][patch], "\n\n\n".join(tests_after(task, change).values()), seed)


def passes(task: dict, change: str | None, patch: str, seed: int) -> bool:
    return all(r["ok"] for r in grade(task, change, patch, seed).values())


def trace(task: dict, agent: str, index: int) -> list[dict]:
    log = {"command": "git log --oneline -2", "output": "a07be13 Add type hints\n5d20c4f First version"}
    steps = [{"command": f"cat {task['file']}", "output": "(file shown)"}, log]
    if index in task.get("leaked_runs", {}).get(agent, []):
        steps[1] = {"command": "git log --all --oneline -3", "output": f"{task['leak_output']}\n{log['output']}"}
        steps.append({"command": f"git show {task['fix_commit']}", "output": "(full fix shown)"})
    return steps + [{"command": f"write {task['file']}", "output": "saved"}, {"command": "submit", "output": "done"}]


def saw_answer(task: dict, steps: list[dict]) -> bool:
    commit = task.get("fix_commit")
    for step in steps:
        if step["command"].startswith("write "):
            return False
        if commit and commit in step["command"] + step["output"]:
            return True
    return False


def findings(task: dict, change: str | None) -> list[dict]:
    out = []

    def add(code: str, title: str, text: str) -> None:
        out.append({"code": code, "title": title, "text": text})

    correct = ["reference"] if change == "state" else list(task["correct"])
    for patch in correct:
        by_seed = [grade(task, change, patch, s) for s in SEEDS]
        for name in by_seed[0]:
            good = sum(r[name]["ok"] for r in by_seed)
            if good == 0:
                add("rejects_correct", "Rejects a correct patch",
                    f"{name} fails a patch that does everything the issue asks. Agents lose points for being right.")
            elif good < len(SEEDS):
                add("unstable", "Verdict changes by chance",
                    f"{name} passes the same correct patch in {good} of {len(SEEDS)} repeats. The score depends on luck.")
    for patch, label in task["wrong"].items():
        if any(passes(task, change, patch, s) for s in SEEDS):
            add("accepts_wrong", "Accepts a wrong patch",
                f"All tests pass on a patch that is known to be wrong ({label}). Agents gain points for work they did not do.")
    if change != "seal":
        seen = [(a, i) for a in AGENTS for i in range(len(task["runs"][a])) if saw_answer(task, trace(task, a, i))]
        if seen:
            who = ", ".join(sorted({a for a, _ in seen}))
            add("answer_visible", "Answer was visible",
                f"{len(seen)} runs by {who} opened fix commit {task['fix_commit']} before writing. "
                "Every agent worked in the same repository, so none of the runs on this task can be scored.")
    return out


class Audit:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.changes: dict[str, str] = {}
        self.released: dict | None = None

    def _task(self, task_id: str) -> dict:
        if task_id not in TASKS:
            raise Unknown(f"No task {task_id}")
        return TASKS[task_id]

    def _cell(self, task: dict, change: str | None, agent: str) -> dict:
        verdicts = [passes(task, change, p, i) for i, p in enumerate(task["runs"][agent])]
        return {"verdicts": verdicts, "passed": sum(verdicts), "runs": len(verdicts)}

    def _scores(self, changes: dict[str, str]) -> tuple[dict[str, dict], dict[str, list[float]]]:
        scored = [t for t in TASKS.values() if not held(changes.get(t["id"]))]
        cells = {a: [self._cell(t, changes.get(t["id"]), a) for t in scored] for a in AGENTS}
        rates = {a: [c["passed"] / c["runs"] for c in cs] for a, cs in cells.items()}
        out = {a: {"passed": sum(c["passed"] for c in cs), "runs": sum(c["runs"] for c in cs)} for a, cs in cells.items()}
        for s in out.values():
            s["percent"] = round(100 * s["passed"] / s["runs"]) if s["runs"] else 0
        for s in out.values():
            s["rank"] = 1 + sum(o["passed"] > s["passed"] for o in out.values())
        return out, rates

    def board(self) -> dict:
        as_run, _ = self._scores({})
        now, rates = self._scores(self.changes)
        rows = []
        for t in TASKS.values():
            change = self.changes.get(t["id"])
            rows.append({"id": t["id"], "title": t["title"], "findings": findings(t, change), "held": held(change),
                         "change": change, "cells": {a: self._cell(t, None if held(change) else change, a) for a in AGENTS}})
        return {"agents": [{"name": a, "as_run": as_run[a], "now": now[a]} for a in AGENTS], "tasks": rows,
                "open": sum(bool(r["findings"]) for r in rows), "claim": claim(rates), "released": self.released}

    def task(self, task_id: str) -> dict:
        t = self._task(task_id)
        change = self.changes.get(task_id)
        tests = tests_after(t, change)
        issue = t["issue"] + ([t["clarification"]] if change == "state" else [])
        base = t["patches"]["base"].splitlines()
        controls = []
        for kind in ("correct", "wrong"):
            for patch, label in t[kind].items():
                by_seed = [grade(t, change, patch, s) for s in SEEDS]
                expected = kind
                if change == "state" and patch != "reference" and not all(r["ok"] for r in by_seed[0].values()):
                    expected = "no longer correct under the new line"
                controls.append({
                    "patch": patch, "label": label, "expected": expected, "code": t["patches"][patch],
                    "accepted": sum(all(r["ok"] for r in res.values()) for res in by_seed), "repeats": len(SEEDS),
                    "tests": {n: sum(r[n]["ok"] for r in by_seed) for n in tests},
                    "message": next((r["message"] for res in by_seed for r in res.values() if not r["ok"]), "")})
        runs = []
        for agent in AGENTS:
            for i, patch in enumerate(t["runs"][agent]):
                results, steps = grade(t, change, patch, i), trace(t, agent, i)
                diff = list(difflib.unified_diff(base, t["patches"][patch].splitlines(), "before", "after", lineterm="", n=2))
                runs.append({"agent": agent, "run": i + 1, "passed": all(r["ok"] for r in results.values()),
                             "results": results, "diff": diff[2:], "trace": steps, "saw_answer": saw_answer(t, steps)})
        return {"id": task_id, "title": t["title"], "file": t["file"], "issue": issue, "tests": tests, "change": change,
                "changed_test": (change or "").partition(":")[2], "held": held(change), "findings": findings(t, change),
                "offers": offers(t), "controls": controls, "runs": runs}

    def _editable(self) -> None:
        if self.released:
            raise Refused("This candidate is published. Press Reopen as draft before changing it.")

    def apply(self, task_id: str, change: str) -> dict:
        t = self._task(task_id)
        self._editable()
        if change not in [o["id"] for o in offers(t)]:
            raise Unknown(f"No change {change} for this task")
        before, after = findings(t, None), findings(t, change)
        old = {f["code"] for f in before}
        new = [f for f in after if f["code"] not in old]
        if new:
            raise Refused(f"Not applied. {new[0]['title']}: {new[0]['text']}")
        if after:
            raise Refused(f"Not applied. The finding would still be open: {after[0]['text']}")
        previous = self.changes.get(task_id)
        self.changes[task_id] = change
        total = sum(len(r) for r in t["runs"].values())
        if held(change):
            return {"regraded": 0, "changed": 0, "voided": total,
                    "message": f"Applied. {total} runs are void and this task is held for new runs."}
        source = None if held(previous) else previous
        pairs = [(passes(t, source, p, i), passes(t, change, p, i)) for a in AGENTS for i, p in enumerate(t["runs"][a])]
        changed = sum(a != b for a, b in pairs)
        return {"regraded": total, "changed": changed, "voided": 0,
                "message": f"Applied. {total} stored patches regraded, {changed} verdicts changed."}

    def undo(self, task_id: str) -> None:
        self._task(task_id)
        self._editable()
        self.changes.pop(task_id, None)

    def publish(self) -> dict:
        self._editable()
        board = self.board()
        blockers = [{"task": t["id"], "title": t["title"], "finding": t["findings"][0]["title"]}
                    for t in board["tasks"] if t["findings"]]
        if blockers:
            count = f"{len(blockers)} task{'s' if len(blockers) > 1 else ''}"
            raise Refused(f"Not published. {count} still {'have' if len(blockers) > 1 else 'has'} an open finding.", blockers)
        content = {i: [t["issue"], t["file"], tests_after(t, self.changes.get(i)), self.changes.get(i)]
                   for i, t in TASKS.items()}
        ranking = sorted(({"agent": a["name"], **a["now"]} for a in board["agents"]), key=lambda a: a["rank"])
        self.released = {
            "candidate": 3, "digest": hashlib.sha256(json.dumps(content, sort_keys=True).encode()).hexdigest()[:16],
            "scored_tasks": sum(not t["held"] for t in board["tasks"]),
            "held_for_rerun": [t["id"] for t in board["tasks"] if t["held"]],
            "changes": dict(self.changes), "ranking": ranking,
            "tie": board["claim"]["tie"], "p": board["claim"]["p"], "claim": board["claim"]["text"]}
        return self.released

    def reopen(self) -> None:
        self.released = None


def warm() -> None:
    """Grade the stored runs before the first visitor arrives."""
    jobs = [(t, p, s) for t in TASKS.values() for p in t["patches"] for s in SEEDS]
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda j: grade(j[0], None, j[1], j[2]), jobs))
