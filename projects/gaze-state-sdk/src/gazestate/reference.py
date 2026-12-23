"""Research reference of the device algorithm, kept separate so the two can be compared."""

import math
from itertools import groupby

LOST, FIXATION, SACCADE = 0, 1, 2
THRESHOLD = 30.0
WINDOW_MS = 2000.0
MIN_RATE_HZ = 50.0
MAX_LOST = 0.30
MIN_FIXATION_MS = 60.0


def classify(samples):
    events = []
    previous = None
    for t, x, y, valid in samples:
        event = LOST
        if valid:
            event = FIXATION
            if previous and previous[3]:
                seconds = (t - previous[0]) / 1000.0
                if seconds > 0 and math.hypot(x - previous[1], y - previous[2]) / seconds > THRESHOLD:
                    event = SACCADE
        events.append(event)
        previous = (t, x, y, valid)
    return events


def summarize(rows, start_ms):
    fixations, saccades, lost = [], 0, 0
    for event, run in groupby(rows, key=lambda row: row[1]):
        run = list(run)
        if event == LOST:
            lost += len(run)
        elif event == SACCADE:
            saccades += 1
        else:
            ms = run[-1][0] - run[0][0]
            if ms >= MIN_FIXATION_MS:
                fixations.append(ms)
    seconds = WINDOW_MS / 1000.0
    window = {
        "start_ms": start_ms,
        "samples": len(rows),
        "rate_hz": len(rows) / seconds,
        "lost_fraction": lost / len(rows) if rows else 1.0,
        "fixations": len(fixations),
        "mean_fixation_ms": sum(fixations) / len(fixations) if fixations else 0.0,
        "saccades": saccades,
        "state": "",
        "withheld": "",
    }
    if window["rate_hz"] < MIN_RATE_HZ:
        window["withheld"] = "sample rate too low"
    elif window["lost_fraction"] > MAX_LOST:
        window["withheld"] = "too much signal lost"
    elif not fixations:
        window["withheld"] = "no stable fixation"
    elif window["mean_fixation_ms"] >= 320.0:
        window["state"] = "sustained attention"
    elif saccades / seconds >= 5.5:
        window["state"] = "visual search"
    else:
        window["state"] = "reading-like"
    return window


def analyze(samples):
    events = classify(samples)
    windows = []
    if not samples:
        return events, windows
    t0, last = samples[0][0], samples[-1][0]
    rows = [(s[0], e) for s, e in zip(samples, events, strict=True)]
    at, k = 0, 0
    while at < len(rows):
        start = t0 + k * WINDOW_MS
        end = at
        while end < len(rows) and rows[end][0] < start + WINDOW_MS:
            end += 1
        if end == len(rows) and last < start + 0.9 * WINDOW_MS:
            break
        windows.append(summarize(rows[at:end], start))
        at, k = end, k + 1
    return events, windows
