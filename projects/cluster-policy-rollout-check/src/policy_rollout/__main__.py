"""The same check in a pipeline. Exit 0: each workspace may ship. 1: at least one is held. 2: the input is wrong."""

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

from .main import clean_decisions, jobs_of
from .release import clock, held_because, markdown, release
from .rollout import BadInput, Workspace, check


def load(path: Path) -> dict:
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError) as e:
        raise BadInput(f"{path}: {e}") from e
    if not isinstance(data, dict):
        raise BadInput(f"{path}: not a JSON object")
    return data


def gather(plans: Path, inventory: dict) -> list[Workspace]:
    """Each plan needs a job list and each job list a plan. A missing one is an error, not a pass."""
    listed = inventory.get("workspaces")
    if not isinstance(listed, dict):
        raise BadInput("The inventory has no workspaces.")
    found = {str(p.parent.relative_to(plans)): p for p in sorted(plans.rglob("tfplan.json"))}
    if not found:
        raise BadInput(f"{plans}: no tfplan.json below this folder")
    if missing := sorted(set(found) ^ set(listed)):
        raise BadInput(f"Plan and inventory do not cover the same units: {', '.join(missing)}")
    return [
        Workspace(
            unit=unit, plan=load(path), jobs=jobs_of(listed[unit], f"The job list of {unit}"),
            team=listed[unit].get("team", ""), production=listed[unit].get("production", True),
            clusters=listed[unit].get("clusters", []), groups=listed[unit].get("groups", {}),
            node_hours=listed[unit].get("node_hours_30d", {}),
        )
        for unit, path in found.items()
    ]  # fmt: skip


def main(argv: list[str] | None = None) -> int:
    a = argparse.ArgumentParser(prog="python -m policy_rollout", description=__doc__)
    a.add_argument("--plans", type=Path, required=True, help="folder that Terragrunt wrote with --json-out-dir")
    a.add_argument("--inventory", type=Path, required=True, help="jobs and groups of each workspace")
    a.add_argument("--decisions", type=Path, help="JSON file with the routes, looks and fixes you chose")
    a.add_argument("--at", type=datetime.fromisoformat, help="time of the apply, now if left out")
    a.add_argument("--markdown", action="store_true", help="print the release plan")
    o = a.parse_args(argv)
    at = o.at or datetime.now(UTC)
    try:
        inventory = load(o.inventory)
        decisions = clean_decisions(load(o.decisions)) if o.decisions else {}
        at = at.replace(tzinfo=UTC) if at.tzinfo is None else at
        result = check(gather(o.plans, inventory), decisions, at, inventory.get("node_types") or {})
    except (BadInput, TypeError, ValueError, AttributeError, KeyError) as e:
        print(f"cannot check: {e}", file=sys.stderr)
        return 2
    if o.markdown:
        print(markdown(release(result["units"], result["errors"])))
    else:
        for u in result["units"]:
            print(f"{'HOLD' if u['route'] == 'hold' else 'SHIP'}  {u['unit']}  ({u['route']})")
            for j in u["jobs"]:
                for f in j["findings"]:
                    start = clock(j["first"])
                    print(f"      {j['status']:8} {j['name']} [{f['path']}] {f['reason']} Next start: {start}")
            if u["route"] == "hold":
                print(f"      {held_because(u)[0]}")
        for e in result["errors"]:
            print(f"HOLD  {e['unit']}  {e['error']}")
    return 1 if result["summary"]["held"] else 0


if __name__ == "__main__":
    sys.exit(main())
