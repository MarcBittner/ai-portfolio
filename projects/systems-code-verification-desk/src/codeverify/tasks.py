import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TASKS = Path(os.environ.get("TASKS_DIR", ROOT / "tasks"))
BUILD = Path(os.environ.get("BUILD_DIR", ROOT / "build"))
VARIANTS = ("candidate", "corrected")
EXT = {"go": "go", "cpp": "hpp", "javascript": "mjs", "python": "py"}
CATEGORIES = {
    "none": "No defect",
    "data_race": "Data race",
    "memory_safety": "Memory safety",
    "resource_leak": "Resource leak",
    "concurrency_logic": "Concurrency logic",
    "performance": "Performance",
}
UNIT = {"id": "unit", "name": "Unit tests", "what": "The tests the answer was written to pass."}


def catalog() -> dict:
    return {t["id"]: t for t in json.loads((TASKS / "catalog.json").read_text())}


def source(task: dict, variant: str) -> str:
    return (TASKS / task["id"] / f"{variant}.{EXT[task['language']]}").read_text()


def layers(task: dict) -> list:
    return [UNIT, *task["layers"]]
