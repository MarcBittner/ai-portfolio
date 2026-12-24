from pathlib import Path

import yaml

from ..model import from_yaml


def _load(name: str) -> dict:
    text = (Path(__file__).parent / name).read_text(encoding="utf-8")
    data = yaml.safe_load(text)
    return {"scenario": from_yaml(text).model_dump(), "answers": data["answers"]}


SAMPLES = [_load("quarter_end_weekend.yaml"), _load("certificate_night.yaml")]
