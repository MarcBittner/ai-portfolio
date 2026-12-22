"""One verification in its own process: task, verifier level and seed in, a JSON verdict out."""

import io
import json
import resource
import sys

from taskbench import sandbox, verifiers
from taskbench.catalog import TASKS


def main() -> None:
    job = json.load(sys.stdin)
    out = sys.stdout
    sys.stdout = io.StringIO()
    resource.setrlimit(resource.RLIMIT_CPU, (4, 5))
    resource.setrlimit(resource.RLIMIT_AS, (400 * 2**20, 400 * 2**20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
    task = TASKS[job["task"]]
    verify = verifiers.VERIFIERS[task.key][1 if job["level"] == "hardened" else 0]
    extra = {"pinned": True} if job["pinned"] and task.pin and job["level"] == "hardened" else {}
    seen: list[str] = []
    try:
        repo_space: dict = {}
        if (task.repo / "records.py").exists():
            repo_space = sandbox.load(task.repo, "records", (task.repo / "records.py").read_text())
        space = sandbox.load(task.repo, task.target, job["source"])
        failure, seen = verify(space, repo_space, job["seed"], **extra)
    except sandbox.Rejected as err:
        failure = f"not run: {err}"
    except BaseException as err:  # noqa: BLE001  untrusted code may raise anything
        failure = f"{type(err).__name__}: {str(err)[:200]}"
    json.dump({"passed": failure is None, "detail": (failure or "")[:400], "seen": seen}, out)


if __name__ == "__main__":
    main()
