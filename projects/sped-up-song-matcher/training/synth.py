"""Made-up tunes and the small synthesizer that plays them. A tune is fixed by its seed."""

import numpy as np

SR = 16000
SECONDS = 8.0
SOUNDS = ["piano", "plucked strings", "organ", "reed", "bells", "flute", "synth lead"]
_SCALES = {"major": [0, 2, 4, 5, 7, 9, 11], "minor": [0, 2, 3, 5, 7, 8, 10]}
_CHORDS = [0, 3, 4, 5, 1, 2]


def _envelope(n: int, attack: float, decay: float) -> np.ndarray:
    t = np.arange(n) / SR
    env = np.minimum(1.0, t / attack) * np.exp(-t * decay)
    tail = min(n, int(0.02 * SR))
    env[n - tail :] *= np.linspace(1, 0, tail)
    return env


def _note(sound: str, midi: float, seconds: float) -> np.ndarray:
    n = max(int(seconds * SR), 64)
    t = np.arange(n) / SR
    f = 440.0 * 2 ** ((midi - 69) / 12)
    partials, attack, decay, vibrato = {
        "piano": ([(1, 1), (2, 0.5), (3, 0.25), (4, 0.12), (5, 0.06)], 0.005, 3.0, 0),
        "plucked strings": ([(1, 1), (2, 0.7), (3, 0.5), (4, 0.35), (5, 0.25), (6, 0.18)], 0.002, 6.0, 0),
        "organ": ([(1, 1), (2, 0.6), (4, 0.4), (8, 0.2)], 0.02, 0.3, 0),
        "reed": ([(1, 1), (3, 0.6), (5, 0.35), (7, 0.2)], 0.03, 0.8, 0.002),
        "bells": ([(1, 1), (2.76, 0.6), (5.4, 0.3)], 0.002, 4.0, 0),
        "flute": ([(1, 1), (2, 0.15), (3, 0.05)], 0.07, 0.5, 0.005),
        "synth lead": ([(k, 1 / k) for k in range(1, 12)], 0.01, 1.2, 0.003),
    }[sound]
    phase = f * t + vibrato * f / 5.5 * np.sin(2 * np.pi * 5.5 * t)
    wave = sum(a * np.sin(2 * np.pi * k * phase) for k, a in partials if f * k < SR / 2)
    return wave * _envelope(n, attack, decay)


def _drum(rng: np.random.Generator, kind: str) -> np.ndarray:
    n = int(0.12 * SR)
    t = np.arange(n) / SR
    if kind == "kick":
        return np.sin(2 * np.pi * (50 * t + 2.0 * (1 - np.exp(-t * 30)))) * np.exp(-t * 25)
    noise = rng.standard_normal(n)
    if kind == "hat":
        return np.diff(noise, prepend=0) * np.exp(-t * 80) * 0.25
    return noise * np.exp(-t * 35) * 0.4


def tune(seed: int) -> tuple[np.ndarray, dict]:
    rng = np.random.default_rng(seed)
    root = int(rng.integers(0, 12))
    mode = str(rng.choice(list(_SCALES)))
    scale = _SCALES[mode]
    bpm = int(rng.integers(72, 141))
    beat = 60 / bpm
    lead, backing = (str(s) for s in rng.choice(SOUNDS, 2, replace=False))
    drums = bool(rng.random() < 0.5)
    bar_count = int(np.ceil(SECONDS / (4 * beat)))
    progression = [0] + [int(c) for c in rng.choice(_CHORDS, 3)]
    out = np.zeros(int((SECONDS + 2) * SR))

    def place(start: float, wave: np.ndarray, gain: float) -> None:
        i = int(start * SR)
        if i < len(out):
            wave = wave[: len(out) - i]
            out[i : i + len(wave)] += gain * wave

    def pitch(degree: int, octave: int) -> int:
        return 12 * (octave + 1) + root + scale[degree % 7] + 12 * (degree // 7)

    # A two-bar rhythm that repeats gives a tune something to be remembered by.
    rhythm = []
    while sum(rhythm) < 8:
        step = float(rng.choice([0.5, 0.5, 1, 1, 1.5, 2]))
        rhythm.append(min(step, 8 - sum(rhythm)))
    degree = int(rng.integers(0, 7))
    motif = []
    for _ in rhythm:
        degree = int(np.clip(degree + rng.choice([-3, -2, -1, -1, 0, 1, 1, 2, 3]), -2, 10))
        motif.append(degree)
    bass_pattern = [(0, 1), (2, 1)] if rng.random() < 0.5 else [(0, 1.5), (0.5 * 3, 0.5), (2, 2)]
    arpeggio = bool(rng.random() < 0.5)

    for bar in range(bar_count):
        t0 = bar * 4 * beat
        chord = progression[bar % len(progression)]
        for offset, length in bass_pattern:
            place(t0 + offset * beat, _note("organ", pitch(chord, 2), length * beat), 0.30)
        if arpeggio:
            for k in range(8):
                place(t0 + k * beat / 2, _note(backing, pitch(chord + 2 * (k % 3), 3), beat), 0.14)
        else:
            for k in range(3):
                place(t0, _note(backing, pitch(chord + 2 * k, 3), 4 * beat), 0.10)
        if drums:
            for k in range(8):
                place(t0 + k * beat / 2, _drum(rng, "hat"), 0.25)
            for k in range(4):
                place(t0 + k * beat, _drum(rng, "kick" if k % 2 == 0 else "snare"), 0.35)
    start, i = 0.0, 0
    while start * beat < SECONDS:
        k = i % len(rhythm)
        variation = 1 if (i // len(rhythm)) % 2 and k >= len(rhythm) - 2 else 0
        place(start * beat, _note(lead, pitch(motif[k] + variation, 4), rhythm[k] * beat), 0.34)
        start += rhythm[k]
        i += 1
    out = out[: int(SECONDS * SR)]
    out[-int(0.05 * SR) :] *= np.linspace(1, 0, int(0.05 * SR))
    out = 0.8 * out / np.abs(out).max()
    info = {"sound": lead, "backing": backing, "bpm": bpm, "mode": mode, "drums": drums}
    return out.astype(np.float32), info
