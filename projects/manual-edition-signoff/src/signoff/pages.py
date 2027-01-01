"""The manual pages on disk, one file per edition, and the fingerprint logged with each build."""

import hashlib
import json
from pathlib import Path

from .manual import EDITIONS, pages


def write(path):
    Path(path).mkdir(parents=True, exist_ok=True)
    for edition in EDITIONS:
        Path(path, f"{edition}.json").write_text(json.dumps(pages(edition)), encoding="utf-8")


def read(path, edition):
    return json.loads(Path(path, f"{edition}.json").read_text(encoding="utf-8"))


def fingerprint(rows):
    return hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()[:12]
