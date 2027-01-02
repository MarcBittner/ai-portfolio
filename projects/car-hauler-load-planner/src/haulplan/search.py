"""One truck: which car stands where."""

import json
from pathlib import Path

DATA = Path(__file__).parent / "data"


def load_truck():
    return json.loads((DATA / "truck.json").read_text())


def judge(cars, truck, miles):
    raise NotImplementedError
