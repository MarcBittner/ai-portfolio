import json
from importlib import resources


def load(name: str):
    return json.loads((resources.files(__package__) / name).read_text(encoding="utf-8"))
