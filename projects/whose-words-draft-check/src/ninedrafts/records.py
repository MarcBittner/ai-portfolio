"""Recorded answers of a Claude model. Nothing is asked while the page runs."""

import hashlib
import json
from functools import lru_cache
from pathlib import Path

from ninedrafts import words

HERE = Path(__file__).resolve().parent
ANSWERS = HERE / "answers"
PROMPTS = HERE / "prompts"
WINDOW = 12


def script(lines):
    return "\n".join(f"{x.id} [{int(x.start) // 60}:{int(x.start) % 60:02d}] {x.speaker}: {x.text}" for x in lines)


def people(show):
    return "\n".join(f"- {p['name']} (also: {', '.join(p['aliases'])})" for p in show.people)


def fill(name, **values):
    text = (PROMPTS / name).read_text(encoding="utf-8")
    for key, value in values.items():
        text = text.replace("{{" + key + "}}", value)
    return text


def window(show, patch):
    from ninedrafts.show import patched  # the show module reads this one
    at = patched(show.lines, patch).id
    return max(1, at - WINDOW), min(len(show.lines), at + WINDOW), at


def reading_prompt(show, first=1, last=None):
    return fill("whose.txt", people=people(show), script=script(show.lines[first - 1:last]))


def judge_prompt(show, sentences):
    listed = "\n".join(f"{n}. {text}" for n, text in enumerate(sentences, 1))
    return fill("judge.txt", people=people(show), script=script(show.lines), sentences=listed)


def key(prompt):
    return hashlib.sha256(prompt.encode()).hexdigest()[:16]


@lru_cache(maxsize=None)
def recorded(prompt_key):
    path = ANSWERS / f"{prompt_key}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def _marks(prompt):
    record = recorded(key(prompt))
    return list(record["answer"].get("marks", [])) if record else None


def reading(show, patch=None):
    """The marks for this wording of the show. A changed passage has its own recording."""
    if not patch:
        found = _marks(reading_prompt(show))
        return found if found is not None else []
    from ninedrafts.show import bare
    base = bare(show.episode)
    marks = _marks(reading_prompt(base)) or []
    first, last, at = window(show, patch)
    new = _marks(reading_prompt(show, first, last))
    covers = [m for m in marks if isinstance(m.get("first"), int) and m["first"] <= at <= (m.get("last") or at)]
    kept = [m for m in marks if m not in covers]
    if new is None:
        # No recording for the new wording: a mark made for the old wording is not used for it.
        return kept + [{"how": "read_aloud", "owner": "", "first": at, "last": at}]
    low = min([m["first"] for m in covers], default=at)
    high = max([m.get("last") or at for m in covers], default=at)
    return kept + [m for m in new if m.get("first", 0) <= high and (m.get("last") or high) >= low]


@lru_cache(maxsize=None)
def judgements():
    """Every recorded judgement, by sentence."""
    found = {}
    for path in sorted(ANSWERS.glob("*.json")):
        record = json.loads(path.read_text(encoding="utf-8"))
        for entry in record.get("judged", []):
            found.setdefault((record["episode"], entry["sentence"]), []).append(entry)
    return found


def line_print(line):
    return f"{line.speaker}|{' '.join(words.tokens(line.text))}"


def judgement(show, sentence):
    """The recorded judgement whose cited lines still read as they did when it was made."""
    options = judgements().get((show.episode, sentence), [])
    options = sorted(options, key=lambda e: e["variant"] != show.variant)
    for entry in options:
        cited = entry["cited"]
        if all(1 <= int(i) <= len(show.lines) and line_print(show.line(int(i))) == was for i, was in cited.items()):
            return entry
    return None
