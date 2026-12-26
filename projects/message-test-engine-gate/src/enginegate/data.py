"""Reads one message test: a row per person, with the video they saw and their view before and after."""

import csv
import io
from dataclasses import dataclass

import numpy as np

CONTROL = "control"
MAX_ROWS = 8_000
MAX_VIDEOS = 10
MAX_GROUPS = 8
MIN_CELL = 15
FIXED = ("content", "weight", "before", "after")


class BadFile(ValueError):
    """The message is shown to the reader as it is."""


@dataclass(frozen=True)
class Test:
    videos: list[str]
    groups: list[str]
    video: np.ndarray  # 0 is control
    weight: np.ndarray
    before: np.ndarray
    after: np.ndarray
    members: np.ndarray  # groups x people, the first row is everyone
    notes: list[str]

    @property
    def cells(self) -> int:
        return len(self.videos) * len(self.groups)


def _number(text: str, line: int, name: str, low: float, high: float) -> float:
    try:
        value = float(text)
    except ValueError:
        value = float("nan")
    if not low <= value <= high:
        raise BadFile(f"Line {line}: {name} is '{text[:30]}'. It must be a number from {low:g} to {high:g}.")
    return value


def read(text: str) -> Test:
    text = text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    try:
        rows = list(csv.reader(io.StringIO(text)))
    except csv.Error:
        raise BadFile("The file cannot be read as CSV. Look for a quote that is opened and not closed.") from None
    if not rows or not any(cell.strip() for cell in rows[0]):
        raise BadFile("The file is empty.")
    head = [name.strip().lower() for name in rows[0]]
    missing = [name for name in FIXED if name not in head]
    if missing:
        raise BadFile(f"Missing column: {', '.join(missing)}. The first line must name the columns, separated by commas.")
    if len(set(head)) != len(head):
        raise BadFile("Two columns have the same name.")
    body = [(line, row) for line, row in enumerate(rows[1:], 2) if any(cell.strip() for cell in row)]
    if len(body) > MAX_ROWS:
        raise BadFile(f"{len(body)} rows. The limit is {MAX_ROWS}.")
    columns: dict[str, list] = {name: [] for name in head}
    for line, row in body:
        if len(row) != len(head):
            raise BadFile(f"Line {line}: {len(row)} cells, the first line has {len(head)}.")
        for name, cell in zip(head, row, strict=True):
            cell = cell.strip()
            if name == "weight":
                columns[name].append(_number(cell, line, name, 0.01, 100))
            elif name in ("before", "after"):
                columns[name].append(_number(cell, line, name, 0, 100))
            elif not cell:
                raise BadFile(f"Line {line}: {name[:30]} is empty.")
            else:
                columns[name].append(cell[:40])

    content = np.array(columns["content"])
    names = list(dict.fromkeys(content.tolist()))
    control = next((name for name in names if name.lower() == CONTROL), None)
    if control is None:
        raise BadFile("No row has 'control' as its content. Lift is measured against a control group.")
    videos = sorted(name for name in names if name != control)
    if not videos:
        raise BadFile("Every row is control. There is no video to measure.")
    if len(videos) > MAX_VIDEOS:
        raise BadFile(f"{len(videos)} videos. The limit is {MAX_VIDEOS}.")
    video = np.array([0 if name == control else videos.index(name) + 1 for name in content.tolist()])

    groups, members, notes = ["Everyone"], [np.ones(len(video), bool)], []
    smallest = np.bincount(video, minlength=len(videos) + 1).min()
    if smallest < MIN_CELL:
        raise BadFile(f"One video or the control group has {smallest} people. Each needs {MIN_CELL} or more.")
    for name in head:
        if name in FIXED:
            continue
        values = np.array(columns[name])
        for value in sorted(set(values.tolist())):
            mask = values == value
            fewest = np.bincount(video[mask], minlength=len(videos) + 1).min()
            if fewest < MIN_CELL or len(groups) >= MAX_GROUPS:
                why = f"a video with {fewest} people" if fewest < MIN_CELL else f"more than {MAX_GROUPS} groups"
                notes.append(f"Group '{value}' is left out: {why}.")
                continue
            groups.append(value)
            members.append(mask)
    if len(notes) > 4:
        notes = [*notes[:4], f"{len(notes) - 4} more groups are left out."]
    before = np.array(columns["before"])
    if any(np.ptp(before[mask & (video == 0)]) == 0 for mask in members):
        raise BadFile("In one group everyone in control has the same 'before' score, so it cannot be used to adjust.")
    return Test(videos, groups, video, np.array(columns["weight"]), before, np.array(columns["after"]),
                np.array(members), notes)
