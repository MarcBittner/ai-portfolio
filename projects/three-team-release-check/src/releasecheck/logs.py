"""Reads the Inspect logs with nothing but gzip and json."""
import gzip
import json
from dataclasses import dataclass
from functools import lru_cache

from .paths import LOGS
from .rule import RUNS


@dataclass(frozen=True)
class Log:
    version: str
    kinds: dict  # case id -> kind
    inputs: dict
    targets: dict
    marks: dict  # case id -> {name: [0 or 1 per run]}
    answers: dict  # case id -> [answer per run]


def _value(score) -> dict:
    if isinstance(score["value"], dict):
        return score["value"]
    return {"pass": int(score["value"] == "C")}


@lru_cache(maxsize=None)
def load(version: str) -> Log:
    raw = json.loads(gzip.decompress((LOGS / f"{version}.json.gz").read_bytes()))
    if raw["status"] != "success":
        raise ValueError(f"the log of {version} did not finish")
    log = Log(version, {}, {}, {}, {}, {})
    for s in sorted(raw["samples"], key=lambda s: s["epoch"]):
        case = s["id"]
        [score] = s["scores"].values()
        log.kinds[case], log.inputs[case], log.targets[case] = s["metadata"]["kind"], s["input"], s["target"]
        log.answers.setdefault(case, []).append(score["answer"])
        for name, mark in _value(score).items():
            log.marks.setdefault(case, {}).setdefault(name, []).append(mark)
    if any(len(a) != RUNS for a in log.answers.values()):
        raise ValueError(f"the log of {version} lacks runs")
    return log
