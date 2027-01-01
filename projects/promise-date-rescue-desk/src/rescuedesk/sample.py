import json
from pathlib import Path

from .model import Plan

FILE = Path(__file__).with_name("sample.json")


def load() -> Plan:
    return Plan.model_validate(json.loads(FILE.read_text()))
