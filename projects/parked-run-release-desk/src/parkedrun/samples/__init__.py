import json
from pathlib import Path

FILES = ("plan", "contracts", "runs")
SAMPLES = {name: Path(__file__).parent / name for name in ("production", "staging")}


def load(name):
    return [json.loads((SAMPLES[name] / f"{part}.json").read_text()) for part in FILES]
