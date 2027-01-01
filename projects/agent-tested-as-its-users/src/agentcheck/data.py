import json
import uuid
from functools import cache
from pathlib import Path

DIR = Path(__file__).resolve().parent / "data"


@cache
def load(name):
    """Shared and read only: copy before changing anything."""
    return json.loads((DIR / f"{name}.json").read_text())


def instructions():
    return (DIR / "instructions.txt").read_text()


def object_id(person):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"person/{person}"))


def account_id(key):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"account/{key}"))
