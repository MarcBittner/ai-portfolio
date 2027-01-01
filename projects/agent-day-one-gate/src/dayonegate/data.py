"""The invented firm: the access catalog, six sample messages and the 120 test hires."""

import json
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).parent
CATALOG = json.loads((ROOT / "catalog.json").read_text())
ITEMS = CATALOG["items"]
DEPARTMENTS = CATALOG["departments"]
AGENT = {"name": "day-one agent", "owner": "IT director", "may": ["create_account", "add_group", "order_laptop"]}


@lru_cache
def samples() -> list[dict]:
    return json.loads((ROOT / "samples.json").read_text())


def sample(sample_id: str) -> dict:
    return next(s for s in samples() if s["id"] == sample_id)


def testset() -> list[dict]:
    return json.loads((ROOT / "testset" / "hires.json").read_text())


def bundle(department: str) -> list[str]:
    """Standard access for a role: what every hire gets, then the department's own."""
    return CATALOG["company"] + DEPARTMENTS[department]


def username(hire: dict) -> str:
    return hire["title"].replace(" ", ".") + "@example.com"


def manager(department: str) -> str:
    return f"the {department.lower()} manager"


def head(department: str) -> str:
    return "the head of IT" if department == "IT" else f"the head of {department.lower()}"
