"""Did the storyboard do what was asked? Only what code can decide is scored; the rest is listed as not judged."""
import re

from .agent import VOICES, Scene, words
from .brief import WORDS_PER_SECOND, Brief

NAMES = {
    "length": "Length is within 15% of what was asked",
    "points": "Every point asked for is in the script",
    "banned": "Nothing ruled out is in the script",
    "voice": "Every scene has a voice that speaks the language",
    "frame": "Picture shape matches the request",
}
NOT_JUDGED = ["Tone and whether it sounds natural", "Whether the facts are right", "Whether people finish watching"]


def check(brief: Brief, scenes: list[Scene]) -> list[dict]:
    script = " ".join(s.script for s in scenes).lower()
    seconds = round(sum(words(s.script) for s in scenes) / WORDS_PER_SECOND)
    missing = [m for m in brief.must if m not in script]
    present = [n for n in brief.never if re.search(rf"\b{re.escape(n)}", script)]
    silent = [s.title for s in scenes if s.voice not in VOICES[brief.language]]
    frame = "9:16" if brief.vertical else "16:9"
    wrong = [s.title for s in scenes if not s.visual.startswith(frame)]
    results = {
        "length": (abs(seconds - brief.seconds) <= brief.seconds * 0.15, f"about {seconds} s for {brief.seconds} s"),
        "points": (not missing, "missing: " + ", ".join(missing) if missing else f"{len(brief.must)} asked for"),
        "banned": (not present, "found: " + ", ".join(present) if present else f"{len(brief.never)} ruled out"),
        "voice": (not silent, f"no {brief.language} voice: " + ", ".join(silent) if silent else brief.language),
        "frame": (not wrong, "wrong: " + ", ".join(wrong) if wrong else frame),
    }
    return [{"key": k, "name": NAMES[k], "passed": ok, "detail": detail} for k, (ok, detail) in results.items()]
