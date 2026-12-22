import hashlib
import json
import os
import platform
import subprocess
import sys
import threading
from pathlib import Path

from taskbench.catalog import TASKS, Task

SRC = str(Path(__file__).resolve().parent.parent)
SEED = 20260
RUNS = 3
SLOTS = threading.Semaphore(2)


def run_once(task: Task, source: str, level: str, pinned: bool = False, seed: int = SEED) -> dict:
    job = {"task": task.key, "source": source, "level": level, "pinned": pinned, "seed": seed}
    with SLOTS:
        try:
            done = subprocess.run(
                [sys.executable, "-m", "taskbench.child"],
                input=json.dumps(job),
                check=False,
                capture_output=True,
                text=True,
                timeout=8,
                env={"PYTHONPATH": SRC, "PYTHONHASHSEED": "0", "PATH": os.defpath},
                cwd="/",
            )
            return json.loads(done.stdout)
        except subprocess.TimeoutExpired:
            return {"passed": False, "detail": "timed out after 8 seconds", "seen": []}
        except json.JSONDecodeError:
            return {"passed": False, "detail": "stopped by the resource limits", "seen": []}


def environment(task: Task) -> dict:
    files = {p.name: p.read_text() for p in sorted(task.repo.glob("*.py"))}
    digest = hashlib.sha256(json.dumps(files).encode()).hexdigest()[:12]
    return {
        "python": platform.python_version(),
        "seed": SEED,
        "repo_digest": digest,
        "command": f"python -m taskbench audit {task.key}",
        "files": files,
    }


def audit(key: str, level: str, pinned: bool = False, runs: int = RUNS) -> dict:
    """Run every candidate against one verifier and decide whether the task can be submitted."""
    task = TASKS[key]
    rows, outputs = [], {}
    for cand in task.candidates:
        source = task.solution(cand.key)
        results = [run_once(task, source, level, pinned) for _ in range(runs)]
        first = results[0]
        # A pinned tie rule makes the by-id answer wrong by definition.
        valid = cand.valid and not (pinned and task.pin and cand.key == "by_id")
        label = cand.label
        if cand.valid and not valid:
            label = "Now incorrect: breaks ties by id"
        rows.append(
            {
                "key": cand.key,
                "label": label,
                "valid": valid,
                "passed": first["passed"],
                "detail": first["detail"],
                "agrees": first["passed"] == valid,
                "deterministic": all(r == first for r in results),
                "source": source,
            }
        )
        if valid:
            outputs[cand.key] = first["seen"]

    problems = []
    accepted_bad = [r["label"] for r in rows if r["passed"] and not r["valid"]]
    if accepted_bad:
        problems.append(f"accepts {len(accepted_bad)} wrong answer(s): {'; '.join(accepted_bad)}")
    rejected_good = [r["label"] for r in rows if not r["passed"] and r["valid"]]
    if rejected_good:
        problems.append(f"rejects a correct answer: {'; '.join(rejected_good)}")
    if not all(r["deterministic"] for r in rows):
        problems.append("gives different results on repeated runs")
    if level == "hardened" and not (pinned and task.pin):
        kept = [v for v in outputs.values() if v]
        differing = sum(len(set(col)) > 1 for col in zip(*kept, strict=False))
        if task.pin and differing:
            problems.append(
                f"the statement is ambiguous: two correct solutions disagree on {differing} of "
                f"{len(kept[0])} inputs"
            )
    return {"task": key, "level": level, "runs": runs, "rows": rows, "problems": problems,
            "ready": not problems}
