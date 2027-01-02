import json
import os
from pathlib import Path

DATA = Path(os.environ.get("DATA_DIR", Path(__file__).parents[2] / "data"))


def load(name: str):
    return json.loads((DATA / name).read_text())


def shirt() -> dict:
    return load("shirt.json")


def shops() -> dict:
    return {s["id"]: s for s in sorted((load(f"shops/{p.name}") for p in (DATA / "shops").glob("*.json")),
                                       key=lambda s: s["order"])}


def voice() -> dict:
    return load("voice.json")


def drafts() -> dict:
    return load("drafts.json")
