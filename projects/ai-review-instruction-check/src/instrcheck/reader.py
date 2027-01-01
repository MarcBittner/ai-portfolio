"""The made-up lawyer who reads the drawn mails: the labels written with the data.

It is given mail numbers and nothing else, so neither the part nor the AI's answer reaches it.
"""

import json
from dataclasses import dataclass
from functools import lru_cache

from . import corpus


@dataclass(frozen=True)
class Reading:
    rel: bool
    advice: bool
    reason: str
    trap: str | None


@lru_cache(maxsize=1)
def _labels():
    return json.loads((corpus.DATA / "labels.json").read_text())


def read(numbers):
    labels = _labels()
    return {no: Reading(**labels[str(no)]) for no in numbers}
