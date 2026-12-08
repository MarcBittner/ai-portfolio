"""Ablation: every task with no capabilities, all of them, and all but one. `python -m capability_harness.evals`"""

import asyncio

from .capabilities import CAPABILITIES
from .runner import run_task
from .world import TASKS


def configs() -> dict[str, list[str]]:
    everything = list(CAPABILITIES)
    return {"bare agent": [], "all capabilities": everything} | {
        f"all but {name}": [c for c in everything if c != name] for name in everything
    }


async def ablation() -> dict:
    rows = []
    for label, enabled in configs().items():
        runs = [await run_task(task_id, enabled) for task_id in TASKS]
        rows.append({
            "config": label,
            "results": {r["task"]: r["passed"] for r in runs},
            "passed": sum(r["passed"] for r in runs),
            "model_requests": sum(r["model_requests"] for r in runs),
            "context_chars_sent": sum(r["context_chars_sent"] for r in runs),
        })
    failures = gate(rows)
    return {"tasks": list(TASKS), "rows": rows, "gate": "pass" if not failures else "fail", "gate_failures": failures}


def gate(rows: list[dict]) -> list[str]:
    by = {r["config"]: r for r in rows}
    failures = [f"full harness fails {t}" for t, ok in by["all capabilities"]["results"].items() if not ok]
    for task in TASKS.values():
        if by[f"all but {task.capability}"]["results"][task.id]:
            failures.append(f"{task.capability} no longer matters for {task.id}")
    return failures


def main() -> int:
    report = asyncio.run(ablation())
    for row in report["rows"]:
        marks = " ".join(f"{t}={'ok' if ok else 'FAIL'}" for t, ok in row["results"].items())
        print(f"{row['config']:22} {row['passed']}/{len(report['tasks'])}  requests={row['model_requests']:3}  {marks}")
    print("gate:", report["gate"], *report["gate_failures"])
    return 0 if report["gate"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
