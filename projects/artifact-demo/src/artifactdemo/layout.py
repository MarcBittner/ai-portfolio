from __future__ import annotations

import json
from pathlib import Path

LAYOUT = json.loads((Path(__file__).parent / "layout.json").read_text())


def position_new_part(design: dict, ref: str, net: str) -> list[int]:
    """New parts sit beside the first IC on the net they serve."""
    anchor = next((p["ref"] for p in design["nets"][net] if p["ref"] in LAYOUT["parts"]), None)
    ax, ay = LAYOUT["parts"].get(anchor, [500, 400])
    dx, dy = LAYOUT["new_part_offset"]
    return [ax + dx, ay + dy]
