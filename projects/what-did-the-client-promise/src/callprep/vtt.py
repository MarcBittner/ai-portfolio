"""A small WebVTT reader for call transcripts with voice tags."""

import re

TIMING = re.compile(r"^(?:(\d+):)?(\d\d):(\d\d)\.(\d{3})\s+-->\s+(?:(\d+):)?(\d\d):(\d\d)\.(\d{3})")
VOICE = re.compile(r"^<v(?:\.[^\s>]*)*\s+([^>]+)>(.*?)(?:</v>)?$", re.DOTALL)


def _ms(hours, minutes, seconds, millis):
    return ((int(hours or 0) * 60 + int(minutes)) * 60 + int(seconds)) * 1000 + int(millis)


def parse(text):
    """Return the turns of a transcript. A cue without a speaker is refused, never guessed."""
    blocks = re.split(r"\n\s*\n", text.replace("\r\n", "\n").lstrip("\ufeff"))
    if not blocks[0].startswith("WEBVTT"):
        raise ValueError("not a WebVTT file")
    turns = []
    for block in blocks[1:]:
        lines = block.strip().split("\n")
        if lines[0].startswith("NOTE") or not lines[0]:
            continue
        at = next((i for i, line in enumerate(lines[:2]) if "-->" in line), None)
        timing = TIMING.match(lines[at]) if at is not None else None
        if not timing:
            raise ValueError(f"cue {len(turns) + 1}: no readable time")
        voice = VOICE.match(" ".join(lines[at + 1 :]).strip())
        if not voice or not voice.group(1).strip() or not voice.group(2).strip():
            raise ValueError(f"cue {len(turns) + 1}: no speaker")
        g = timing.groups()
        turns.append(
            {
                "turn_no": len(turns) + 1,
                "start_ms": _ms(*g[:4]),
                "end_ms": _ms(*g[4:]),
                "speaker": voice.group(1).strip(),
                "text": voice.group(2).strip(),
            }
        )
    return turns
