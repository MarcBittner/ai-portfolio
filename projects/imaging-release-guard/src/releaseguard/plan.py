import json
from pathlib import Path

PLAN = Path(__file__).with_name("plan.json")


def resources(path: Path = PLAN) -> dict[str, dict]:
    """Resources from `terraform show -json <planfile>`, keyed by address."""
    data = json.loads(path.read_text())
    return {
        r["address"]: {"type": r["type"], "values": r["change"]["after"]}
        for r in data["resource_changes"]
        if r["change"]["after"] is not None
    }
