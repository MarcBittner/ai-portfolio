"""Reads Inspect .eval log files (a zip of JSON members) with no need for Inspect itself."""
import json
import os
import zipfile
from dataclasses import dataclass
from functools import cache
from pathlib import Path

DATA = Path(os.environ.get("DATA_DIR") or Path(__file__).resolve().parents[2] / "data")


@dataclass(frozen=True)
class Run:
    version: str
    prompt: str
    results: dict  # case id -> scorer mark -> one character per epoch
    answers: dict  # case id -> answer of the first epoch
    same: dict  # case id -> all five answers read alike

    @property
    def accuracy(self):
        bits = [b for marks in self.results.values() for b in marks.values()]
        return sum(b.count("1") for b in bits) / sum(len(b) for b in bits)


@cache
def load(version):
    path = DATA / "logs" / f"{version}.eval"
    with zipfile.ZipFile(path) as archive:
        header = json.loads(archive.read("header.json"))
        samples = {}
        for name in archive.namelist():
            if name.startswith("samples/"):
                sample = json.loads(archive.read(name))
                samples[(str(sample["id"]), int(sample["epoch"]))] = next(iter(sample["scores"].values()))
    results, answers, same = {}, {}, {}
    for case_id, epoch in sorted(samples):
        score = samples[(case_id, epoch)]
        value = score["value"] if isinstance(score["value"], dict) else {"exact_word": score["value"]}
        marks = results.setdefault(case_id, {})
        for mark, letter in value.items():
            marks[mark] = marks.get(mark, "") + ("1" if letter == "C" else "0")
        first = answers.setdefault(case_id, score["answer"])
        same[case_id] = same.get(case_id, True) and first == score["answer"]
    return Run(version, header["eval"]["metadata"]["prompt"], results, answers, same)
