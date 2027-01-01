"""The invented sample: seven plans that Terraform made, and the jobs of seven workspaces."""

import json
from functools import lru_cache
from pathlib import Path

from ..rollout import Workspace

HERE = Path(__file__).parent


@lru_cache(maxsize=1)
def inventory() -> dict:
    return json.loads((HERE / "inventory.json").read_text())


def workspaces(plans: Path = HERE / "plans", data: dict | None = None) -> list[Workspace]:
    data = data or inventory()
    return [
        Workspace(
            unit=unit,
            plan=json.loads((plans / unit / "tfplan.json").read_text()),
            jobs=w["jobs"],
            team=w.get("team", ""),
            production=w.get("production", True),
            clusters=w.get("clusters", []),
            groups=w.get("groups", {}),
            node_hours=w.get("node_hours_30d", {}),
        )
        for unit, w in data["workspaces"].items()
    ]
