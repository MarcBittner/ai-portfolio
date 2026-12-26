"""Transcripts come in many shapes. This reads the common ones, says what it assumed, and runs the usual checks."""
import csv
import io
import json
import re

import numpy as np

from .gate import CODES, fits
from .wav import MAX_SECONDS

MAX_TURNS = 200
MAX_TEXT = 2000
NAMES = {
    "start": ("start", "start_s", "start_sec", "start_time", "begin", "from", "start_ms", "begin_ms"),
    "end": ("end", "end_s", "end_sec", "end_time", "stop", "to", "end_ms", "stop_ms"),
    "speaker": ("speaker", "role", "speaker_label", "who", "channel"),
    "text": ("text", "transcript", "utterance", "words", "content"),
    "code": ("code", "label", "annotation", "tag"),
}
PEOPLE = {
    "clinician": ("clinician", "therapist", "counselor", "counsellor", "interviewer", "rater", "provider", "doctor"),
    "participant": ("participant", "patient", "client", "subject", "member"),
}


class BadTranscript(ValueError):
    pass


def _rows(text):
    text = text.strip().lstrip("\ufeff")
    if not text:
        raise BadTranscript("The transcript is empty. Paste one line per turn: start, end, speaker, text.")
    if text[0] in "[{":
        try:
            data = json.loads(text)
        except (ValueError, RecursionError) as e:
            raise BadTranscript("The transcript starts like JSON but is not valid JSON.") from e
        if isinstance(data, dict):
            data = next((data[k] for k in ("turns", "segments", "utterances") if isinstance(data.get(k), list)), None)
        if not isinstance(data, list) or not all(isinstance(r, dict) for r in data):
            raise BadTranscript("The JSON needs a list of turns, or an object with a list named turns or segments.")
        return [{str(k).strip().lower(): v for k, v in r.items()} for r in data]
    head = text.split("\n", 1)[0]
    try:
        table = csv.reader(io.StringIO(text), delimiter=max(",\t;|", key=head.count))
        lines = [r for r in table if any(c.strip() for c in r)]
    except csv.Error as e:
        raise BadTranscript(f"The transcript could not be read as a table: {e}.") from e
    names = [c.strip().lower() for c in lines[0]]
    for n, r in enumerate(lines[1:], 1):
        if len(r) > len(names):
            raise BadTranscript(f"Turn {n} has {len(r)} fields and the first line names {len(names)}. "
                                "Put double quotes around text that contains the separator.")
    return [dict(zip(names, r, strict=False)) for r in lines[1:]]


def _seconds(value, n):
    text = str(value).strip().replace(",", ".")
    clock = re.fullmatch(r"(?:(\d{1,2}):)?(\d{1,3}):(\d{1,2}(?:\.\d+)?)", text)
    if clock:
        return int(clock[1] or 0) * 3600 + int(clock[2]) * 60 + float(clock[3])
    if not re.fullmatch(r"\d{1,9}(\.\d{1,9})?", text):
        raise BadTranscript(f"Turn {n}: “{text[:30]}” is not a time. Use seconds, or minutes and seconds like 1:07.5.")
    return float(text)


def parse(text, length):
    """Turns in one shape, and a plain list of what was assumed on the way."""
    rows, said = _rows(text), []
    if not rows:
        raise BadTranscript("The transcript has a first line but no turns.")
    if len(rows) > MAX_TURNS:
        raise BadTranscript(f"The transcript has {len(rows)} turns. At most {MAX_TURNS} are read here.")
    columns = {}
    for want, names in NAMES.items():
        hit = next((n for n in names if n in rows[0]), None)
        if hit is None and want != "code":
            raise BadTranscript(f"No column for {want}. Name it one of: {', '.join(names[:5])}.")
        columns[want] = hit
        if hit and hit != want:
            said.append(f"Read column “{hit}” as {want}.")
    known = {c.lower(): c for c in CODES} | {v[0].lower(): c for c, v in CODES.items()}
    who = {n: role for role, names in PEOPLE.items() for n in names}
    turns = []
    for n, r in enumerate(rows, 1):
        name = str(r.get(columns["speaker"]) or "").strip().lower()
        if name not in who:
            raise BadTranscript(f"Turn {n}: speaker “{name[:30]}” is not known here. Use clinician or participant "
                                "(therapist, patient, client and similar names also work).")
        words = " ".join(str(r.get(columns["text"]) or "").split())
        if not words or len(words) > MAX_TEXT:
            fault = f"longer than {MAX_TEXT} characters" if words else "empty"
            raise BadTranscript(f"Turn {n}: the text is {fault}.")
        code = " ".join(str((r.get(columns["code"]) if columns["code"] else "") or "").split()).lower()
        if code and code not in known:
            raise BadTranscript(f"Turn {n}: code “{code[:30]}” is not in the scheme. Use one of: {', '.join(CODES)}.")
        if name != who[name] and (line := f"Read speaker “{name}” as {who[name]}.") not in said:
            said.append(line)
        turns.append(dict(start=_seconds(r.get(columns["start"]), n), end=_seconds(r.get(columns["end"]), n),
                          speaker=who[name], text=words, code=known.get(code)))
    last = max(t["end"] for t in turns)
    if columns["end"].endswith("_ms") or (last > 20 * length and last / 1000 <= length + 1):
        for t in turns:
            t.update(start=t["start"] / 1000, end=t["end"] / 1000)
        said.append("Read the times as milliseconds.")
    for n, t in enumerate(turns, 1):
        if t["end"] <= t["start"]:
            raise BadTranscript(f"Turn {n} ends at {t['end']:.2f} s, before or when it starts.")
        if t["end"] > min(length, MAX_SECONDS + 1) + .5:
            raise BadTranscript(f"Turn {n} ends at {t['end']:.2f} s, but the recording is {length:.2f} s long.")
        if n > 1 and t["start"] < turns[n - 2]["start"]:
            raise BadTranscript(f"Turn {n} starts before turn {n - 1}. Sort the turns by time.")
    if len({t["speaker"] for t in turns}) < 2:
        raise BadTranscript("Every turn has the same speaker. The check needs a transcript with two people.")
    return turns, said


def usual_checks(sessions, sound):
    """What a pipeline normally looks at. `sound`: per session its length and the seconds of speech in each turn."""
    turns = [(s, i, t) for s in sessions for i, t in enumerate(s["turns"])]
    rate = np.array([len(t["text"].split()) / (t["end"] - t["start"]) for _, _, t in turns])
    overlap = sum(max(0, a["end"] - b["start"]) > .3 for s in sessions
                  for a, b in zip(s["turns"], s["turns"][1:], strict=False))
    past = sum(s["turns"][-1]["end"] > sound[s["id"]]["length"] + .1 for s in sessions)
    silent = sum(sound[s["id"]]["speech"][i] < .1 for s, i, _ in turns)
    misfit = sum(not fits(t["code"], t["speaker"]) for _, _, t in turns)
    alone = sum(len({t["speaker"] for t in s["turns"]}) < 2 for s in sessions)
    homes = {}
    for s in sessions:
        homes.setdefault(s["participant"], set()).add(s["split"])
    crossed = sum(len(h) > 1 for h in homes.values())
    checks = [
        ("Turns have a start, an end, a speaker and words",
         sum(not (t["text"] and t["end"] > t["start"]) for _, _, t in turns), f"{len(turns)} turns"),
        ("Turns do not overlap by more than 0.3 s", overlap, f"{len(sessions)} sessions"),
        ("The transcript ends inside the recording", past, f"{len(sessions)} sessions"),
        ("Turns contain speech", silent, f"{len(turns)} turns"),
        ("Speaking rate is between 0.5 and 7 words a second", int(((rate < .5) | (rate > 7)).sum()),
         f"{rate.min():.1f} to {rate.max():.1f}"),
        ("Both speakers appear in each session", alone, f"{len(sessions)} sessions"),
        ("Codes fit the speaker the transcript names", misfit, f"{sum(bool(t['code']) for *_, t in turns)} codes"),
        ("No participant is in both training and test", crossed, f"{len(homes)} participants"),
    ]
    return [dict(name=n, bad=int(bad), seen=seen) for n, bad, seen in checks]
