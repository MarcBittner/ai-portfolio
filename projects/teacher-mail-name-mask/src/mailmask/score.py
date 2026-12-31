"""Count, on made-up mails with every name marked, how many names are found and how many are missed."""

import json
import re
from functools import lru_cache
from importlib.resources import files

from .mask import check

_MARK = re.compile(r"\[\[(.*?)\]\]")


def unmark(marked: str) -> tuple[str, list[tuple[int, int]]]:
    text, names, last = "", [], 0
    for m in _MARK.finditer(marked):
        text += marked[last : m.start()]
        names.append((len(text), len(text) + len(m.group(1))))
        text += m.group(1)
        last = m.end()
    return text + marked[last:], names


def count(mails: list[str]) -> dict:
    out = {"mails": len(mails), "names": 0, "hidden": 0, "marked": 0, "missed": 0,
           "mails_ready": 0, "mails_held": 0, "ready_with_a_name_left": 0,
           "held_with_no_name_left": 0, "missed_examples": []}
    for number, marked in enumerate(mails, 1):
        text, names = unmark(marked)
        got = check(text)
        left = 0
        for start, end in names:
            out["names"] += 1
            covered = {i for s in got.spans for i in range(s.start, s.end)}
            if all(i in covered or not text[i].isalnum() for i in range(start, end)):
                out["hidden"] += 1
                continue
            left += 1
            if any(d["start"] < end and d["end"] > start for d in got.doubts):
                out["marked"] += 1
            else:
                out["missed"] += 1
                out["missed_examples"].append(
                    {"name": text[start:end], "mail": number, "sent": got.status == "ready"}
                )
        out["mails_" + got.status] += 1
        if got.status == "ready" and left:
            out["ready_with_a_name_left"] += 1
        if got.status == "held" and not left:
            out["held_with_no_name_left"] += 1
    return out


@lru_cache(maxsize=1)
def test_set_score() -> dict:
    path = files("mailmask").joinpath("data/test_mails.json")
    return count(json.loads(path.read_text(encoding="utf-8")))


test_set_score.__test__ = False
