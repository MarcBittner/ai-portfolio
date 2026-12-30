"""The rules that keep or drop a clip, and what a source then costs per usable hour."""

from dataclasses import dataclass

from .audio import same_audio

CORE_HOUR_USD = 0.04


@dataclass(frozen=True)
class Rules:
    min_rate: int = 16000
    min_snr_db: float = 15.0
    max_clipped_pct: float = 0.5
    max_silence_pct: float = 60.0
    min_high_band_db: float = -38.0
    require_license: bool = True


REASONS = {
    "license": "no licence that allows training",
    "duplicate": "same audio as an earlier clip",
    "rate": "sample rate too low",
    "upsampled": "little above 4.5 kHz: telephone audio saved at a higher rate",
    "clipped": "clipped",
    "noise": "too noisy",
    "silence": "mostly silence",
}


def faults(m: dict, licence: str, rules: Rules) -> list[str]:
    out = []
    if rules.require_license and not licence:
        out.append("license")
    if m["rate"] < rules.min_rate:
        out.append("rate")
    elif m["rate"] >= 16000 and m["high_band_db"] < rules.min_high_band_db:
        out.append("upsampled")
    if m["clipped_pct"] > rules.max_clipped_pct:
        out.append("clipped")
    if m["snr_db"] < rules.min_snr_db:
        out.append("noise")
    if m["silence_pct"] > rules.max_silence_pct:
        out.append("silence")
    return out


def screen(clips: list[dict], rules: Rules) -> list[dict]:
    """clips: {id, licence, metrics}. A duplicate is of a clip already kept."""
    kept: list[str] = []
    rows = []
    for c in clips:
        m = c["metrics"]
        bad = faults(m, c["licence"], rules)
        if not bad and any(same_audio(m["print"], p) for p in kept):
            bad = ["duplicate"]
        if not bad:
            kept.append(m["print"])
        row = {k: v for k, v in m.items() if k != "print"}
        rows.append({"id": c["id"], "licence": c["licence"], "keep": not bad, "why": bad, **row})
    return rows


def economics(rows: list[dict], hours: float, usd_per_hour: float, speed: float, workers: int) -> dict:
    """speed: seconds of audio one worker checks per second, as measured."""
    sampled = sum(r["seconds"] for r in rows)
    share = sum(r["seconds"] for r in rows if r["keep"]) / sampled if sampled else 0.0
    usable = hours * share
    core_hours = hours / speed
    compute = core_hours * CORE_HOUR_USD
    total = hours * usd_per_hour + compute
    return {
        "kept": sum(r["keep"] for r in rows),
        "clips": len(rows),
        "yield_pct": round(100 * share, 1),
        "usable_hours": round(usable),
        "compute_usd": round(compute, 2),
        "total_usd": round(total),
        "usd_per_usable_hour": round(total / usable, 2) if usable else None,
        "days": round(core_hours / workers / 24, 2),
    }
