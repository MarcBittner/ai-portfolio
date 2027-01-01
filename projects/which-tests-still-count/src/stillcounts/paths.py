import csv
import hashlib
import os
from pathlib import Path

ROOT = Path(os.environ.get("APP_ROOT") or Path(__file__).resolve().parents[2])


def table(path):
    with open(path, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def requirement_print(text):
    return hashlib.sha256(" ".join(text.split()).encode()).hexdigest()
