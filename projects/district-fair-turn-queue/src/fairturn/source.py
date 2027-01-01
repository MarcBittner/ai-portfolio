"""The file and line a finding or a guard points at, looked up in the running code."""

from functools import lru_cache
from pathlib import Path


@lru_cache
def where(file, text):
    for number, line in enumerate(Path(__file__).with_name(file).read_text().splitlines(), 1):
        if text in line:
            return f"src/fairturn/{file}:{number}"
    raise LookupError(f"{text!r} is not in {file}")
