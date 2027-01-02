"""WebVTT with voice tags, as far as a talk show transcript needs it."""

import re
from dataclasses import dataclass

TIMING = re.compile(r"^(\S+) --> (\S+)")
VOICE = re.compile(r"<v(?:\.[^ >]+)? ([^>]+)>(.*?)(?=</v>|<v[ .]|$)")


@dataclass
class Segment:
    cue: int
    start: float
    end: float
    speaker: str
    text: str


def seconds(stamp):
    total = 0.0
    for part in stamp.split(":"):
        total = total * 60 + float(part)
    return total


def stamp(value):
    millis = round(value * 1000)
    return f"{millis // 3600000:02d}:{millis // 60000 % 60:02d}:{millis % 60000 // 1000:02d}.{millis % 1000:03d}"


def unescape(text):
    return text.replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&")


def escape(text):
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def parse(source):
    blocks = re.split(r"\n\s*\n", source.replace("\r\n", "\n"))
    if not blocks[0].lstrip("\ufeff").startswith("WEBVTT"):
        raise ValueError("not a WebVTT file")
    segments, cue = [], 0
    for block in blocks[1:]:
        rows = block.strip().split("\n")
        for index, row in enumerate(rows):
            timing = TIMING.match(row)
            if timing:
                cue += 1
                body = " ".join(rows[index + 1:])
                for speaker, text in VOICE.findall(body) or [("", body)]:
                    segments.append(Segment(cue, seconds(timing[1]), seconds(timing[2]), speaker.strip(),
                                            unescape(re.sub(r"<[^>]+>", "", text)).strip()))
                break
    return segments


def write(segments):
    out, cues = ["WEBVTT"], {}
    for segment in segments:
        cues.setdefault(segment.cue, []).append(segment)
    for parts in cues.values():
        body = " ".join(f"<v {p.speaker}>{escape(p.text)}</v>" for p in parts)
        out.append(f"{stamp(parts[0].start)} --> {stamp(parts[0].end)}\n{body}")
    return "\n\n".join(out) + "\n"
