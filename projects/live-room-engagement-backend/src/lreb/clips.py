from __future__ import annotations


def suggest(hist: list[tuple[int, int]], bin_s: int, min_ratio: float = 3.0, pad_bins: int = 1,
            max_clips: int = 5) -> list[dict]:
    """Clip windows around reaction-density peaks. hist is (bin_index, count) for non-empty bins."""
    if not hist:
        return []
    counts = {b: c for b, c in hist}
    total = sum(counts.values())
    span = max(counts) + 1
    mean = total / span
    floor = max(5, mean * min_ratio)
    peaks = sorted((b for b, c in counts.items() if c >= floor), key=lambda b: -counts[b])
    taken: list[tuple[int, int]] = []
    out = []
    for b in peaks:
        lo, hi = max(0, b - pad_bins), b + pad_bins + 1
        if any(not (hi <= t0 or lo >= t1) for t0, t1 in taken):
            continue
        taken.append((lo, hi))
        out.append({
            "start_s": lo * bin_s, "end_s": hi * bin_s, "peak_s": b * bin_s,
            "reactions": sum(counts.get(i, 0) for i in range(lo, hi)),
            "peak_vs_mean": round(counts[b] / mean, 1),
        })
        if len(out) == max_clips:
            break
    return sorted(out, key=lambda c: c["start_s"])
