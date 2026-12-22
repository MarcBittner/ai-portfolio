import argparse
import sys

from patchgrader.grader import TASKS, grade


def main() -> int:
    ap = argparse.ArgumentParser(prog="patchgrader", description="Grade ML engineering patches.")
    ap.add_argument("task", nargs="?", choices=list(TASKS), help="default: every task")
    ap.add_argument("--patch", help="default: every patch of the task")
    args = ap.parse_args()
    for task_id in [args.task] if args.task else TASKS:
        for patch in TASKS[task_id].patches:
            if args.patch and patch.id != args.patch:
                continue
            result = grade(task_id, patch.id)
            print(f"{result['verdict']:6} {task_id} / {patch.id}")
            for c in result["checks"]:
                mark = "pass" if c["passed"] else "FAIL"
                print(f"       {mark}  {c['name']}: {c['measured']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
