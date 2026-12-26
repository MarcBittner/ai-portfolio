from functools import cache
from pathlib import Path

FOLDER = Path(__file__).parent / "sample"


@cache
def sample() -> dict:
    return {
        "requirement": (FOLDER / "requirement.txt").read_text().strip(),
        "files": {name: (FOLDER / f"{name}.csv").read_text() for name in ("nav", "benchmark", "distributions", "errors")},
        "budget": 2,
    }
