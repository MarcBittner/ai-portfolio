"""Checks on a run. Every figure a finding states is computed here."""

from functools import cache

import numpy as np

from . import data

SUBSYNC_LIMIT_G = 0.20
ORDERS = {"sub": (0.30, 0.70), "1x": (0.95, 1.05), "2x": (1.95, 2.05)}


def _spans(mask, t, min_s, join_s=10.0):
    """Runs of True, joining those that noise at a threshold split apart."""
    edges = np.flatnonzero(np.diff(np.r_[0, mask.astype(int), 0]))
    joined = []
    for a, b in zip(edges[::2], edges[1::2], strict=True):
        if joined and t[a] - t[joined[-1][1] - 1] <= join_s:
            joined[-1][1] = b
        else:
            joined.append([a, b])
    return [(float(t[a]), float(t[b - 1])) for a, b in joined if (b - a) / data.RATE_HZ >= min_s]


def spectrum(x):
    """Single-sided amplitude in g with a Hann window."""
    w = np.hanning(x.size)
    return np.fft.rfftfreq(x.size, 1 / data.VIB_RATE_HZ), 2 * np.abs(np.fft.rfft(x * w)) / w.sum()


@cache
def order_amplitudes(run_id):
    bursts, shaft = data.vibration(run_id)
    out = {k: [] for k in ORDERS}
    for x, f in zip(bursts, shaft, strict=True):
        freq, amp = spectrum(x)
        for k, (lo, hi) in ORDERS.items():
            out[k].append(float(amp[(freq >= lo * f) & (freq <= hi * f)].max()))
    return out


def _finding(run_id, n, channel, kind, severity, start, end, value, text):
    return {"id": f"{run_id}-F{n}", "channel": channel, "kind": kind, "severity": severity,
            "start_s": round(start, 1), "end_s": round(end, 1), "value": round(value, 2), "text": text}


@cache
def findings(run_id):
    t, ch = data.channels(run_id)
    ref = data.channels(data.REFERENCE_RUN)[1]
    hold = (t >= data.HOLD[0]) & (t < data.HOLD[1])
    raw = []
    for key, c in data.CHANNELS.items():
        x, label, unit = ch[key], c["label"], c["unit"]
        over = np.zeros(t.size, bool)
        if c["hi"] is not None:
            over |= x > c["hi"]
        if c["lo"] is not None:
            over |= x < c["lo"]
        for a, b in _spans(over, t, 1.0):
            part = x[(t >= a) & (t <= b)]
            peak = float(np.nanmax(part) if c["hi"] is not None and np.nanmax(part) > c["hi"] else np.nanmin(part))
            limit = c["hi"] if c["hi"] is not None and peak > c["hi"] else c["lo"]
            raw.append((key, "limit", "high", a, b, peak,
                        f"{label} reached {peak:.0f} {unit}, past the limit of {limit:.0f} {unit}, for {b - a + 1 / data.RATE_HZ:.0f} s."))
        for a, b in _spans(np.isnan(x), t, 2.0):
            secs = b - a + 1 / data.RATE_HZ
            raw.append((key, "dropout", "medium", a, b, secs, f"{label} sent no data for {secs:.0f} s."))
        delta = float(np.nanmean(x[hold]) - np.mean(ref[key][hold]))
        if abs(delta) > c["drift"]:
            raw.append((key, "drift", "medium", float(data.HOLD[0]), float(data.HOLD[1]), delta,
                        f"{label} averaged {delta:+.1f} {unit} against reference run {data.REFERENCE_RUN} during the hold (allowed ±{c['drift']:g})."))
    sub = order_amplitudes(run_id)["sub"]
    bad = [(at, a) for at, a in zip(data.VIB_TIMES, sub, strict=True) if a > SUBSYNC_LIMIT_G]
    if bad:
        peak = max(a for _, a in bad)
        raw.append(("vibration", "subsynchronous", "high", float(bad[0][0]), float(bad[-1][0]), peak,
                    f"Bearing vibration below shaft speed (about 0.43 of it) grew to {peak:.2f} g from {bad[0][0]} s (limit {SUBSYNC_LIMIT_G:.2f} g)."))
    raw.sort(key=lambda r: (r[3], r[0]))
    return tuple(_finding(run_id, i + 1, *r) for i, r in enumerate(raw))


def verdict(run_id, decisions):
    """decisions: {finding id: {"call": "confirm"|"dismiss", "reason": str}}."""
    found = findings(run_id)
    known = {f["id"] for f in found}
    for fid, d in decisions.items():
        if fid not in known:
            raise ValueError("decisions", f"{fid} is not a finding of {run_id}")
        if d["call"] == "dismiss" and not d.get("reason", "").strip():
            raise ValueError("reason", f"Dismissing {fid} needs a reason")
    open_ids = [f["id"] for f in found if f["id"] not in decisions]
    confirmed = [f["id"] for f in found if decisions.get(f["id"], {}).get("call") == "confirm"]
    hold = [f["id"] for f in found if f["id"] in confirmed and f["severity"] == "high"]
    if hold:
        state = "hold"
    elif open_ids:
        state = "open"
    elif confirmed:
        state = "cleared_with_actions"
    else:
        state = "cleared"
    return {"run": run_id, "unit": data.RUNS[run_id]["unit"], "state": state,
            "open": open_ids, "confirmed": confirmed, "holding": hold}
