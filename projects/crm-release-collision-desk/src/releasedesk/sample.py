"""The invented brokerage's org, its six change requests, 40 renewals and one expected event for each."""

import json
from functools import cache
from pathlib import Path

HERE = Path(__file__).parent / "sample"


def _tree(root: Path) -> dict[str, str]:
    return {p.relative_to(root).as_posix(): p.read_text() for p in sorted(root.rglob("*")) if p.is_file()}


@cache
def _packed() -> str:
    changes = json.loads((HERE / "changes.json").read_text())
    for c in changes:
        folder = HERE / "changes" / c["id"]
        c["files"] = _tree(folder) if folder.is_dir() else {}
    return json.dumps(
        {
            "org": _tree(HERE / "org"),
            "changes": changes,
            "records": (HERE / "renewals.csv").read_text(),
            "events": (HERE / "events.csv").read_text(),
            "admins": {"Ines": 5, "Tobias": 5},
        }
    )


def workspace() -> dict:
    return json.loads(_packed())
