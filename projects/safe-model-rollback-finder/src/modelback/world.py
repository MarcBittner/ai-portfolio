"""The made-up hospital: discharges, the data feed and its changes, images, versions, bad nights."""

from __future__ import annotations

import datetime as dt
import hashlib
import json

import numpy as np
import pandas as pd

UMOL_PER_MGDL = 88.4  # stated assumption: creatinine is 113.12 g/mol
YEAR_SIZE = 20_000
EXAMPLES = 40
TOLERANCE = 1e-6
HOSPITALS = ("A", "B", "C")
OLD_SKLEARN = "1.5.2"

# What the data feed changed, and when. Nothing changes the patients, only how they arrive.
CHANGES = {
    "column_order": ("2025-03-20", "Feed columns arrive in a new order"),
    "stay_renamed": ("2025-11-10", "The column for days in hospital has a new name"),
    "albumin_zero": ("2025-12-08", "A missing albumin arrives as 0, not empty"),
    "creatinine_umol": ("2026-03-25", "Hospitals B and C send creatinine in micromol/L"),
    "codes_swapped": ("2026-04-06", "Two discharge destination codes swapped"),
    "bnp_text": ("2026-07-15", "Very high heart-strain results arrive as the text >5000"),
    "albumin_grams_litre": ("2026-11-23", "Albumin arrives in g/L instead of g/dL"),
}

OLD_CODES = {1: "home", 2: "home_care", 3: "nursing", 4: "left_early"}
NEW_CODES = {1: "home", 2: "nursing", 3: "home_care", 4: "left_early"}

# version: release date, feature code release, months the approval lasts
VERSIONS = {
    1: ("2025-01-15", "fc1", 18),
    2: ("2025-02-12", "fc1", 18),
    3: ("2025-03-05", "fc1", 18),
    4: ("2025-04-15", "fc2", 18),
    5: ("2025-05-20", "fc2", 18),
    6: ("2025-06-17", "fc2", 18),
    7: ("2025-07-22", "fc3", 18),
    8: ("2025-09-09", "fc3", 12),
    9: ("2025-10-21", "fc4", 18),
    10: ("2026-01-13", "fc5", 18),
    11: ("2026-02-10", "fc5", 18),
    12: ("2026-03-17", "fc6", 18),
    13: ("2026-04-28", "fc7", 18),
}
LIVE = 13
OLD_LIBRARY_VERSIONS = (1, 2, 3, 4, 5, 6, 7, 8)
APPROVER = "Clinical model review group"

# date, image tag. A rebuild packs the files of the day it is built.
IMAGE_PUSHES = [(VERSIONS[v][0], f"release-{v}") for v in VERSIONS] + [
    ("2026-05-12", "release-7"),
    ("2026-10-01", "release-13-patch1"),
    ("2026-10-15", "release-13-patch2"),
]

NIGHTS = {
    "n1": {"date": "2026-06-10", "marked_bad": {11: "2026-02-27"}, "files": {}},
    "n2": {"date": "2026-08-19", "marked_bad": {11: "2026-02-27"}, "files": {}},
    "n3": {"date": "2026-09-23", "marked_bad": {11: "2026-02-27"}, "files": {9: "resaved", 10: "refitted"}},
    "n4": {"date": "2026-10-28", "marked_bad": {11: "2026-02-27", 9: "2026-10-05"}, "files": {10: "refitted"}},
    "n5": {"date": "2026-11-25", "marked_bad": {11: "2026-02-27"}, "files": {}},
}
DEFAULT_NIGHT = "n1"

WAYS = {
    "model": "The model alone",
    "model_code": "The model and its feature code",
    "model_code_image": "The model, its feature code and its image",
}
DEFAULT_WAY = "model_code"


def changes_on(date: str) -> frozenset[str]:
    return frozenset(c for c, (since, _) in CHANGES.items() if since <= date)


def add_months(date: str, months: int) -> str:
    d = dt.date.fromisoformat(date)
    y, m = divmod(d.month - 1 + months, 12)
    return dt.date(d.year + y, m + 1, min(d.day, 28)).isoformat()


def discharges(n: int = YEAR_SIZE, seed: int = 2027) -> pd.DataFrame:
    """Source records as the hospital systems hold them, before any feed."""
    rng = np.random.default_rng(seed)
    dx = rng.choice(["heart", "lung", "kidney", "diabetes", "other"], n, p=[0.22, 0.18, 0.10, 0.18, 0.32])
    creat = np.exp(rng.normal(0.0, 0.3, n)) * np.where(dx == "kidney", 1.9, 1.0)
    albumin = np.clip(rng.normal(3.6, 0.5, n), 1.5, 5.2).round(1)
    albumin[rng.random(n) < 0.18] = np.nan
    bnp = np.exp(rng.normal(np.log(600), 1.0, n)).round(0)
    bnp[(dx != "heart") | (rng.random(n) < 0.5)] = np.nan
    return pd.DataFrame(
        {
            "patient": np.arange(1, n + 1),
            "hospital": rng.choice(HOSPITALS, n, p=[0.40, 0.35, 0.25]),
            "age": np.clip(rng.normal(66, 15, n), 18, 97).astype(int),
            "prior_admissions": rng.poisson(0.8, n),
            "stay_days": 1 + rng.poisson(3.5, n),
            "creatinine": creat.round(2),
            "sodium": rng.normal(138, 4, n).round(0),
            "albumin": albumin,
            "hemoglobin": rng.normal(12.4, 1.8, n).round(1),
            "destination": rng.choice(["home", "home_care", "nursing", "left_early"], n, p=[0.6, 0.2, 0.17, 0.03]),
            "diagnosis": dx,
            "bnp": bnp,
            "weekend": (rng.random(n) < 0.28).astype(int),
        }
    )


def returned(source: pd.DataFrame, seed: int) -> np.ndarray:
    """Made-up outcome: did the patient come back within 30 days."""
    s = source
    z = (
        -3.2
        + 0.025 * (s.age - 60)
        + 0.55 * s.prior_admissions
        + 0.08 * s.stay_days
        + 0.6 * (s.creatinine - 1)
        - 0.5 * (s.albumin.fillna(3.6) - 3.6)
        - 0.03 * (s.sodium - 138)
        + 0.6 * (s.destination == "nursing")
        + 0.3 * (s.destination == "home_care")
        + 0.5 * (s.diagnosis == "heart")
        + 0.4 * (s.diagnosis == "kidney")
        + 1.4 * (s.bnp.fillna(0) > 900)
        + 0.25 * s.weekend
        + 0.3 * (s.hemoglobin < 11)
    )
    return (np.random.default_rng(seed).random(len(s)) < 1 / (1 + np.exp(-z))).astype(int)


def feed(source: pd.DataFrame, changes: frozenset[str]) -> pd.DataFrame:
    """The table the scoring job receives for these records."""
    albumin = source.albumin.copy()
    if "albumin_grams_litre" in changes:
        albumin = (albumin * 10).round(0)
    if "albumin_zero" in changes:
        albumin = albumin.fillna(0.0)
    creatinine = source.creatinine.astype(float)
    unit = pd.Series("mg/dL", index=source.index, dtype=object)
    if "creatinine_umol" in changes:
        si = source.hospital.isin(["B", "C"])
        creatinine = creatinine.where(~si, (creatinine * UMOL_PER_MGDL).round(3))
        unit = unit.where(~si, "umol/L")
    codes = NEW_CODES if "codes_swapped" in changes else OLD_CODES
    code_of = {name: code for code, name in codes.items()}
    bnp = source.bnp.astype(object)
    if "bnp_text" in changes:
        bnp = bnp.mask(source.bnp > 5000, ">5000")
    table = pd.DataFrame(
        {
            "patient": source.patient,
            "hospital": source.hospital,
            "age": source.age,
            "prior_admissions": source.prior_admissions,
            "los_days": source.stay_days,
            "creatinine": creatinine,
            "sodium": source.sodium,
            "albumin": albumin,
            "hemoglobin": source.hemoglobin,
            "discharge_code": source.destination.map(code_of).astype(int),
            "diagnosis": source.diagnosis,
            "bnp": bnp,
            "weekend": source.weekend,
            "creatinine_unit": unit,
        }
    )
    if "column_order" in changes:
        cols = list(table.columns)
        i, j = cols.index("creatinine"), cols.index("sodium")
        cols[i], cols[j] = cols[j], cols[i]
        table = table[cols]
    if "stay_renamed" in changes:
        table = table.rename(columns={"los_days": "length_of_stay"})
    return table


def image_built(date: str, sklearn_version: str) -> dict:
    """What an image packs besides the libraries: the code list and the column name map."""
    changes = changes_on(date)
    image = {
        "built": date,
        "sklearn": sklearn_version,
        "codes": NEW_CODES if "codes_swapped" in changes else OLD_CODES,
        # new name -> name older code asks for
        "aliases": {"length_of_stay": "los_days"} if "stay_renamed" in changes else {},
    }
    image["digest"] = "sha256:" + hashlib.sha256(json.dumps(image, sort_keys=True).encode()).hexdigest()
    return image


def image_for(version: int, date: str, current_sklearn: str) -> dict:
    """The image under a version's release tag as of a date."""
    pushed = [d for d, tag in IMAGE_PUSHES if tag == f"release-{version}" and d <= date]
    built = max(pushed)
    old = version in OLD_LIBRARY_VERSIONS and built == VERSIONS[version][0]
    return image_built(built, OLD_SKLEARN if old else current_sklearn)


def pieces(way: str, version: int, night: str, current_sklearn: str) -> tuple[str, dict]:
    """The feature code release and the image that go back with a version."""
    date = NIGHTS[night]["date"]
    live_built = max(d for d, tag in IMAGE_PUSHES if tag.startswith(f"release-{LIVE}") and d <= date)
    todays = image_built(live_built, current_sklearn)
    if way == "model":
        return VERSIONS[LIVE][1], todays
    if way == "model_code":
        return VERSIONS[version][1], todays
    return VERSIONS[version][1], image_for(version, date, current_sklearn)


def original_pieces(version: int, library: str) -> tuple[str, dict, frozenset[str]]:
    """Feature code, image and feed changes on the day a version was released."""
    date, release, _ = VERSIONS[version]
    return release, image_for(version, date, library), changes_on(date)
