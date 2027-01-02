"""Which answers were really wrong. Made up with the day; used to count customers, never to raise the alarm."""

import gzip
import json

from .store import DATA


def load() -> dict:
    with gzip.open(DATA / "truth.json.gz", "rt") as file:
        return {model: set(numbers) for model, numbers in json.load(file).items()}
