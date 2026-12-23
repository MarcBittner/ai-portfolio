"""Invented eye-tracking windows. Every value is generated; no real recording is used."""

from dataclasses import dataclass

import numpy as np

SOURCE_HZ = 250
WINDOW_SECONDS = 10
CAMERAS = {
    "lab": {"label": "Lab tracker, 250 Hz", "hz": 250, "gaze_noise": 0.05, "dropout": 0.005},
    "headset": {"label": "Headset, 120 Hz", "hz": 120, "gaze_noise": 0.15, "dropout": 0.02},
    "webcam": {"label": "Laptop or phone camera, 30 Hz", "hz": 30, "gaze_noise": 0.6, "dropout": 0.05},
}
AGE_GROUPS = ("18-29", "30-49", "50+")


@dataclass(frozen=True)
class Person:
    pid: int
    age: str
    glasses: bool
    pupil: float
    blink_rate: float
    blink_s: float
    saccade_v: float
    # How strongly drowsiness shows in eyelids, saccades and pupil differs between people.
    lid_w: float
    sac_w: float
    pup_w: float


def person(pid: int) -> Person:
    r = np.random.default_rng([7, pid])
    age = AGE_GROUPS[pid % 3]
    return Person(
        pid=pid,
        age=age,
        glasses=bool(r.random() < 0.35),
        pupil=float(r.uniform(3.2, 5.8) - (0.6 if age == "50+" else 0)),
        blink_rate=float(r.uniform(0.15, 0.35)),
        blink_s=float(r.uniform(0.11, 0.22)),
        saccade_v=float(r.uniform(220, 420) * (0.85 if age == "50+" else 1)),
        lid_w=float(r.uniform(0.1, 1.0)),
        sac_w=float(r.uniform(0.1, 1.0)),
        pup_w=float(r.uniform(0.1, 1.0)),
    )


def window(p: Person, sleepiness: float, camera: str, seed: int) -> np.ndarray:
    """Return (samples, 4): gaze x deg, gaze y deg, pupil mm, eyelid openness 0..1. Lost samples are NaN."""
    r = np.random.default_rng([11, p.pid, seed])
    cam = CAMERAS[camera]
    n = SOURCE_HZ * WINDOW_SECONDS
    t = np.arange(n) / SOURCE_HZ
    s = float(np.clip(sleepiness + r.normal(0, 0.08), 0, 1))

    gaze = np.zeros((n, 2))
    pos = r.normal(0, 3, 2)
    i = 0
    while i < n:
        fix = int(r.uniform(0.18, 0.55 + 0.35 * s * p.sac_w) * SOURCE_HZ)
        gaze[i : i + fix] = pos
        i += fix
        if i >= n:
            break
        target = np.clip(pos + r.normal(0, 5, 2), -15, 15)
        peak = p.saccade_v * (1 - 0.35 * s * p.sac_w) * r.uniform(0.85, 1.15)
        dur = max(3, int(1.9 * np.linalg.norm(target - pos) / peak * SOURCE_HZ))
        ramp = (1 - np.cos(np.linspace(0, np.pi, dur))) / 2
        seg = pos + np.outer(ramp, target - pos)
        gaze[i : i + dur] = seg[: n - i]
        i += dur
        pos = target
    gaze += r.normal(0, cam["gaze_noise"] * (1.5 if p.glasses else 1), (n, 2))

    openness = np.clip(0.95 - 0.2 * s * p.lid_w + r.normal(0, 0.02, n), 0, 1)
    rate = p.blink_rate * (1 + 0.8 * s * p.lid_w)
    for start in r.uniform(0, WINDOW_SECONDS, r.poisson(rate * WINDOW_SECONDS)):
        length = p.blink_s * (1 + 1.6 * s * p.lid_w) * r.lognormal(0, 0.25)
        inside = (t >= start) & (t < start + length)
        openness[inside] = r.uniform(0, 0.1)

    phase = r.uniform(0, 2 * np.pi, 2)
    slow = np.sin(2 * np.pi * r.uniform(0.15, 0.4) * t + phase[0])
    pupil = (
        p.pupil
        - 0.35 * s * p.pup_w
        + (0.07 + 0.3 * s * p.pup_w) * slow
        + 0.05 * np.sin(2 * np.pi * 1.3 * t + phase[1])
        + r.normal(0, 0.05 * (2 if camera == "webcam" else 1), n)
        + r.normal(0, 0.25)
    )

    out = np.column_stack([gaze, pupil, openness])
    idx = (np.arange(int(cam["hz"] * WINDOW_SECONDS)) * SOURCE_HZ / cam["hz"]).astype(int)
    out = out[idx]
    hz = cam["hz"]
    for start in r.integers(0, len(out), r.poisson(cam["dropout"] * len(out) / (0.2 * hz))):
        out[start : start + int(0.2 * hz), :3] = np.nan
    out[out[:, 3] < 0.2, :3] = np.nan
    return out


def drive(p: Person, camera: str, windows: int = 40) -> tuple[list[np.ndarray], np.ndarray]:
    """One long session in which sleepiness rises unevenly. Returns windows and 0/1 drowsy labels."""
    r = np.random.default_rng([13, p.pid])
    level = np.clip(np.linspace(0.05, 0.9, windows) + 0.22 * np.sin(np.linspace(0, 9, windows))
                    + r.normal(0, 0.07, windows), 0, 1)
    return [window(p, float(v), camera, i) for i, v in enumerate(level)], (level > 0.5).astype(int)
