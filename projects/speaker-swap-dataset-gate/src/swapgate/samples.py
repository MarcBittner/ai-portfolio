"""The invented sessions, their recordings, and the voice result for each. Nothing here changes after it is read."""
import json
import threading
from functools import lru_cache
from pathlib import Path

from . import voice, wav

DATA = Path(__file__).parent / "data"
SESSIONS = json.loads((DATA / "sessions.json").read_text())
BY_ID = {s["id"]: s for s in SESSIONS}
_lock = threading.Lock()


def recording(sid):
    return wav.read((DATA / "audio" / f"{sid}.wav").read_bytes())


def listen(wave, turns):
    features, voiced = voice.frames(wave)
    return voice.compare(features, voiced, [(t["start"], t["end"]) for t in turns])


@lru_cache(maxsize=64)
def _heard(sid):
    wave = recording(sid)
    return dict(length=len(wave) / wav.RATE, voices=listen(wave, BY_ID[sid]["turns"]))


def heard(sid):
    with _lock:
        return _heard(sid)
