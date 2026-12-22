"""Invented county road survey data: deterministic, so every visitor sees the same numbers."""

import numpy as np
import pandas as pd

DISTRICTS = ("North", "East", "South", "West")
FEATURES = ["crack_pct", "rut_mm", "roughness_iri", "patch_pct", "age_years", "daily_traffic", "drainage"]
DRAINAGE = {"good": 0, "fair": 1, "poor": 2}
LIMITS = {
    "crack_pct": (0, 100),
    "rut_mm": (0, 60),
    "roughness_iri": (30, 600),
    "patch_pct": (0, 100),
    "age_years": (0, 80),
    "daily_traffic": (0, 80000),
}
LABELS = {
    "crack_pct": "Cracked area (%)",
    "rut_mm": "Rut depth (mm)",
    "roughness_iri": "Roughness (IRI, in/mi)",
    "patch_pct": "Patched area (%)",
    "age_years": "Years since resurfacing",
    "daily_traffic": "Vehicles per day",
    "drainage": "Drainage rating",
}


def sections(n: int, seed: int, prefix: str) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    district = rng.choice(DISTRICTS, n)
    age = rng.uniform(1, 30, n)
    traffic = np.round(rng.lognormal(7.8, 0.9, n)).clip(100, 60000)
    drainage = rng.choice(["good", "fair", "poor"], n, p=[0.5, 0.33, 0.17])
    wet = np.array([DRAINAGE[d] for d in drainage])
    wear = (age / 30 + 0.35 * np.log10(traffic / 2500) + 0.18 * wet + rng.normal(0, 0.22, n)).clip(0, 2)
    crack = (rng.gamma(2.0, 3.0, n) + 24 * wear**2 - 4).clip(0, 95)
    rut = (2 + 9 * wear + rng.normal(0, 2.2, n)).clip(0, 45)
    iri = (70 + 85 * wear + rng.normal(0, 22, n)).clip(40, 420)
    patch = (rng.gamma(1.4, 3.0, n) + 5 * wear - 2).clip(0, 70)
    score = (
        0.075 * crack
        + 0.21 * rut
        + 0.012 * iri
        + 1.5 * ((wet == 2) & (age > 15))
        + 1.3 * ((crack > 20) & (traffic > 4000))
        + 0.03 * patch
        - 7.0
    )
    failing = rng.random(n) < 1 / (1 + np.exp(-2.0 * score))
    frame = pd.DataFrame(
        {
            "section_id": [f"{prefix}-{i:05d}" for i in range(n)],
            "district": district,
            "crack_pct": crack.round(1),
            "rut_mm": rut.round(1),
            "roughness_iri": iri.round(0),
            "patch_pct": patch.round(1),
            "age_years": age.round(0),
            "daily_traffic": traffic,
            "drainage": drainage,
            "failing": failing.astype(int),
        }
    )
    col, row = rng.integers(0, 20, n), rng.integers(0, 20, n)
    east = np.isin(district, ["East", "South"]).astype(int)
    south = np.isin(district, ["South", "West"]).astype(int)
    frame["x"] = east * 210 + col * 10
    frame["y"] = south * 210 + row * 10
    frame["vertical"] = rng.integers(0, 2, n)
    return frame


def raw_batch() -> pd.DataFrame:
    """The field delivery as received, including the faults a real one carries."""
    frame = sections(4000, seed=7, prefix="RS")
    frame.loc[[11, 402, 1733], "rut_mm"] = [-3.0, 88.0, -1.0]
    frame.loc[[57, 905, 2210, 3051], "roughness_iri"] = np.nan
    frame.loc[[316, 1204], "crack_pct"] = [140.0, 212.0]
    frame.loc[[640], "district"] = "Unassigned"
    return pd.concat([frame, frame.iloc[[20, 21, 22]]], ignore_index=True)


def ingest(raw: pd.DataFrame) -> tuple[pd.DataFrame, list[dict]]:
    reason = pd.Series("", index=raw.index)

    def reject(mask: pd.Series, text: str) -> None:
        reason[mask & (reason == "")] = text

    reject(raw.section_id.duplicated(), "duplicate section id")
    reject(~raw.district.isin(DISTRICTS), "district not in county list")
    for column, (low, high) in LIMITS.items():
        reject(raw[column].isna(), f"{LABELS[column]} missing")
        reject(~raw[column].between(low, high) & raw[column].notna(), f"{LABELS[column]} out of range")
    bad = reason != ""
    rejected = [{"section_id": raw.section_id[i], "reason": reason[i]} for i in raw.index[bad]]
    return raw[~bad].reset_index(drop=True), rejected


def features(frame: pd.DataFrame) -> pd.DataFrame:
    out = frame[FEATURES].copy()
    out["drainage"] = out["drainage"].map(DRAINAGE)
    out["daily_traffic"] = np.log10(out["daily_traffic"])
    return out


def next_cycle(scenario: str) -> pd.DataFrame:
    frame = sections(1200, seed=99, prefix="NX")
    if scenario == "new_camera":
        west = frame.district == "West"
        frame.loc[west, "rut_mm"] = (frame.loc[west, "rut_mm"] * 0.45).round(1)
        frame.loc[west, "crack_pct"] = (frame.loc[west, "crack_pct"] * 0.55).round(1)
    return frame
