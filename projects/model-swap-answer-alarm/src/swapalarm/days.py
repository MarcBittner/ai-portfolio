"""The 200 made days, one byte a request: kind, the scorer's verdict, and whether the score is missing."""

import gzip
import json
from dataclasses import dataclass

from .store import DATA, draw

KINDS = ["order", "returns", "setup", "warranty", "billing"]
PER_DAY = 7200
DRAWS = [draw(i) for i in range(PER_DAY)]


@dataclass
class Day:
    drop: list | None  # [kind, extra wrong share, hour it starts]
    rows: bytes

    def scored(self, per_20: int) -> list:
        return [(i * 12, KINDS[b & 7], (b >> 3) & 1) for i, b in enumerate(self.rows) if DRAWS[i] < per_20 and not b & 16]


def load(part: str) -> list[Day]:
    key = [d for d in json.loads((DATA / "days_key.json").read_text()) if d["part"] == part]
    blob = gzip.decompress((DATA / f"days_{part}.bin.gz").read_bytes())
    return [Day(d["drop"], blob[n * PER_DAY:(n + 1) * PER_DAY]) for n, d in enumerate(key)]
