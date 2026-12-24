"""The invented window every visitor starts from."""

import json
from pathlib import Path

HERE = Path(__file__).parent


def load() -> dict:
    space = json.loads((HERE / "window.json").read_text())
    for cluster in space["clusters"]:
        cluster["live"] = (HERE / cluster["live"]).read_text()
    for change in space["changes"]:
        change["artefacts"] = [{"name": f, "text": (HERE / f).read_text()} for f in change.pop("files")]
    return space
