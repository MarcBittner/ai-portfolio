"""Cut a `terraform test -json -verbose` log down to the resource changes of its one plan."""

import json
import sys


def trim(lines):
    plans = [d["test_plan"] for d in map(json.loads, lines) if d.get("type") == "test_plan"]
    if len(plans) != 1:
        raise SystemExit(f"expected one plan, found {len(plans)}")
    plan = plans[0]
    return {"plan_format_version": plan["plan_format_version"], "resource_changes": plan["resource_changes"]}


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as log:
        json.dump(trim(log), sys.stdout, indent=1, sort_keys=True)
        sys.stdout.write("\n")
