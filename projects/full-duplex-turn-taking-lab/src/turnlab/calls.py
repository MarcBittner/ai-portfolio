"""Synthetic 20 ms frame streams for live-call situations, with ground-truth labels.

The audio front end is simulated: each frame carries a voice-activity score and a
"sentence complete" score such as a small text model would emit. The decision logic that
consumes them (turn_taking.py) is the real code under test.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field

FRAME_MS = 20

CLASSES = {
    "clean_turn": "Caller answers in one go and stops. Agent should reply quickly.",
    "mid_sentence_pause": "Caller pauses 400-800 ms to find a number, then continues. Agent must not cut in.",
    "trailing_filler": "Caller ends on 'and...' or 'um' and keeps going after a pause. Agent must wait.",
    "backchannel": "Caller says 'mm-hm' while the agent talks. Agent must keep talking.",
    "real_barge_in": "Caller interrupts the agent with a real answer. Agent must stop fast.",
    "line_noise": "A cough or line click while the agent talks. Agent must keep talking.",
}


@dataclass
class Call:
    id: str
    klass: str
    frames: list[tuple[float, float]]
    true_end_ms: int | None = None
    agent_window: tuple[int, int] | None = None
    user_onset_ms: int | None = None
    segments: list[dict] = field(default_factory=list)


def _seg(frames, segs, start, dur, kind, vad, complete):
    n = max(1, dur // FRAME_MS)
    segs.append({"start_ms": start, "end_ms": start + n * FRAME_MS, "kind": kind})
    return n


def build(klass: str, seed: int, call_id: str | None = None) -> Call:
    r = random.Random(f"{klass}:{seed}")
    frames: list[tuple[float, float]] = []
    segs: list[dict] = []

    def add(dur, kind, complete=0.1):
        start = len(frames) * FRAME_MS
        n = _seg(frames, segs, start, dur, kind, 0, 0)
        for _ in range(n):
            if kind == "speech":
                v = min(1.0, max(0.0, r.gauss(0.9, 0.07)))
            elif kind == "noise":
                v = min(1.0, max(0.0, r.gauss(0.62, 0.12)))
            else:
                v = min(1.0, max(0.0, abs(r.gauss(0.04, 0.04))))
            c = min(1.0, max(0.0, r.gauss(complete, 0.06)))
            frames.append((v, c))

    call = Call(id=call_id or f"{klass}-{seed}", klass=klass, frames=frames, segments=segs)
    add(r.randint(200, 400), "silence")
    if klass == "clean_turn":
        add(r.randint(1400, 2600), "speech", 0.9)
        call.true_end_ms = len(frames) * FRAME_MS
        add(2400, "silence", 0.9)
    elif klass == "mid_sentence_pause":
        add(r.randint(900, 1500), "speech", 0.12)
        add(r.randint(420, 780), "silence", 0.12)
        add(r.randint(700, 1200), "speech", 0.9)
        call.true_end_ms = len(frames) * FRAME_MS
        add(2400, "silence", 0.9)
    elif klass == "trailing_filler":
        add(r.randint(900, 1500), "speech", 0.1)
        add(r.randint(520, 900), "silence", 0.1)
        add(r.randint(800, 1300), "speech", 0.9)
        call.true_end_ms = len(frames) * FRAME_MS
        add(2400, "silence", 0.9)
    else:
        a0 = len(frames) * FRAME_MS
        add(r.randint(1200, 1800), "silence", 0.5)
        onset = len(frames) * FRAME_MS
        if klass == "backchannel":
            add(r.randint(260, 460), "speech", 0.3)
        elif klass == "real_barge_in":
            add(r.randint(1300, 2000), "speech", 0.85)
        else:
            add(r.randint(80, 200), "noise", 0.2)
        call.user_onset_ms = onset
        add(r.randint(1200, 1800), "silence", 0.5)
        call.agent_window = (a0, len(frames) * FRAME_MS)
    return call


def corpus(per_class: int = 12) -> list[Call]:
    return [build(k, s) for k in CLASSES for s in range(per_class)]
