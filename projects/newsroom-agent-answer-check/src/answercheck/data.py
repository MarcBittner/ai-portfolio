"""Reads the invented archive, test set, recorded answers and hand marks."""

import json
from functools import cache
from pathlib import Path

HERE = Path(__file__).resolve().parent / "data"
ROOT = Path(__file__).resolve().parents[2]


@cache
def _load(name):
    return json.loads((HERE / name).read_text())


def docs():
    return {d["id"]: d for d in _load("archive.json")}


def questions():
    return _load("questions.json")


def answers(key):
    return _load(f"answers-{key}.json")


def marks():
    return _load("marks.json")["marks"]
