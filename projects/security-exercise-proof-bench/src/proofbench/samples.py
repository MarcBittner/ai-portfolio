from pathlib import Path

import yaml

from .prove import Exercise


def load() -> dict:
    data = yaml.safe_load(Path(__file__).with_name("samples.yaml").read_text())
    return {"chapter": data["chapter"], "exercises": [Exercise.model_validate(e) for e in data["exercises"]]}
