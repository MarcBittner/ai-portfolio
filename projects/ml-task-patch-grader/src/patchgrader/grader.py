import inspect
import threading
from dataclasses import asdict

import torch

from patchgrader.tasks import activation_memory, kv_cache, nan_loss, reproducible_training

TASKS = {
    t.id: t
    for t in (nan_loss.TASK, kv_cache.TASK, activation_memory.TASK, reproducible_training.TASK)
}
# The memory meter and the global RNG are process wide, so one grading run at a time.
_lock = threading.Lock()


def catalog() -> list[dict]:
    return [
        {
            "id": t.id,
            "title": t.title,
            "symptom": t.symptom,
            "spec": t.spec,
            "knob": t.knob,
            "patches": [
                {"id": p.id, "title": p.title, "claim": p.claim,
                 "source": "\n".join(map(inspect.getsource, (p.code, *p.helpers)))}
                for p in t.patches
            ],
        }
        for t in TASKS.values()
    ]


def grade(task_id: str, patch_id: str, value: float | None = None) -> dict:
    task = TASKS[task_id]
    patch = next((p for p in task.patches if p.id == patch_id), None)
    if patch is None:
        raise KeyError(patch_id)
    if task.knob:
        value = task.knob["default"] if value is None else value
        value = min(max(value, task.knob["min"]), task.knob["max"])
    with _lock:
        torch.set_num_threads(1)
        checks, note = task.run(patch, value or 0)
    return {
        "task": task_id,
        "patch": patch_id,
        "value": value,
        "verdict": "ACCEPT" if all(c.passed for c in checks) else "REJECT",
        "checks": [asdict(c) for c in checks],
        "note": note,
    }
