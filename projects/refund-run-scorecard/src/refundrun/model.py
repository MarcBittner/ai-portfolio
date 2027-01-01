"""Recorded answers of a Claude model, looked up by the exact prompt. See record.py for how they were made."""

import hashlib
import json
from pathlib import Path

FILE = Path(__file__).parent / "recorded.json"


def key(system: str, prompt: str) -> str:
    return hashlib.sha256(f"{system}\n\x00{prompt}".encode()).hexdigest()


class NotRecorded(LookupError):
    pass


class Recorded:
    def __init__(self, path: Path = FILE):
        self.calls = json.loads(path.read_text())["calls"] if path.exists() else {}

    def __call__(self, system: str, prompt: str) -> dict:
        try:
            return self.calls[key(system, prompt)]
        except KeyError:
            raise NotRecorded("no recorded answer for this prompt: run record.py again") from None
