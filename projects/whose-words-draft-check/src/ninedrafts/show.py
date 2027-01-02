"""An episode: its lines, its people, and for each line whose words these are."""

import json
from dataclasses import dataclass, field
from pathlib import Path

from ninedrafts import marks, records, vtt

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"


@dataclass
class Line:
    id: int
    cue: int
    start: float
    end: float
    speaker: str
    text: str
    owner: str = ""
    how: str = "own"

    def __post_init__(self):
        self.owner = self.owner or self.speaker


@dataclass
class Show:
    episode: str
    variant: str
    lines: list
    people: list
    title: str = ""
    about: str = ""
    accepted: list = field(default_factory=list)
    refused: list = field(default_factory=list)

    def line(self, ident):
        return self.lines[ident - 1]

    def person(self, name):
        return next((p for p in self.people if p["name"] == name), None)


def read_json(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def patched(lines, patch):
    """One line of the transcript corrected: its words or its speaker."""
    minutes, secs = patch["at"].split(":")
    at = int(minutes) * 60 + int(secs)
    line = next(x for x in lines if int(x.start) == at)
    if "text" in patch:
        line.text = patch["text"]
    if "speaker" in patch:
        line.speaker = line.owner = patch["speaker"]
    return line


def choices():
    return read_json("choices.json")


def bare(episode, patch=None):
    cast = read_json(f"{episode}_cast.json")
    source = (DATA / f"{episode}.vtt").read_text(encoding="utf-8")
    lines = [Line(n, s.cue, s.start, s.end, s.speaker, s.text) for n, s in enumerate(vtt.parse(source), 1)]
    if patch:
        patched(lines, patch)
    return Show(episode, "A", lines, cast["people"], cast["title"], cast["about"])


def load(episode, variant="A", reading=None):
    patch = next((c["patch"] for c in choices() if c["id"] == variant), None) if variant != "A" else None
    loaded = bare(episode, patch)
    loaded.variant = variant
    marks.apply(loaded, records.reading(loaded, patch) if reading is None else reading)
    return loaded
