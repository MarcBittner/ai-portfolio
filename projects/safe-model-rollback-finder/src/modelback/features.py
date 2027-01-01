"""The six releases of the feature code: the step that turns feed rows into model inputs."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from .world import UMOL_PER_MGDL

USUAL_ALBUMIN = 3.6  # the middle value used when none was measured

# by_position: reads creatinine and sodium by column number. converts: reads the unit column.
# zero_is_missing: treats albumin 0 as not measured. ages: age group boundaries.
# reads_above: understands a result written ">5000".
RELEASES = {
    "fc1": dict(by_position=True, converts=False, zero_is_missing=False, ages=(50, 65, 80), reads_above=False),
    "fc2": dict(by_position=False, converts=False, zero_is_missing=False, ages=(50, 65, 80), reads_above=False),
    "fc3": dict(by_position=False, converts=True, zero_is_missing=True, ages=(45, 65, 75), reads_above=False),
    "fc4": dict(by_position=False, converts=True, zero_is_missing=False, ages=(45, 65, 75), reads_above=False),
    "fc5": dict(by_position=False, converts=False, zero_is_missing=True, ages=(50, 70, 80), reads_above=False),
    "fc6": dict(by_position=False, converts=True, zero_is_missing=True, ages=(45, 65, 75), reads_above=True),
}


def build(release: str, table: pd.DataFrame, image: dict, inputs: list[str] | None = None) -> pd.DataFrame:
    """Model inputs for a feed table. Raises KeyError when the code asks for a column that is not there."""
    r = RELEASES[release]
    for new, old in image["aliases"].items():
        if new in table.columns:
            table = table.assign(**{old: table[new]})
    if r["by_position"]:
        creatinine, sodium = table.iloc[:, 5].astype(float), table.iloc[:, 6].astype(float)
    else:
        creatinine, sodium = table["creatinine"].astype(float), table["sodium"].astype(float)
    if r["converts"]:
        si = table["creatinine_unit"] == "umol/L"
        creatinine = creatinine.where(~si, (creatinine / UMOL_PER_MGDL).round(2))
    albumin = table["albumin"].astype(float)
    if r["zero_is_missing"]:
        albumin = albumin.mask(albumin == 0)
    # fc6 came with the renamed column; earlier releases still ask for the old name.
    stay = table["length_of_stay"] if release in ("fc5", "fc6") and "length_of_stay" in table else table["los_days"]
    bnp = table["bnp"]
    if r["reads_above"]:
        bnp = bnp.map(lambda v: v[1:] if isinstance(v, str) and v.startswith(">") else v)
    bnp = pd.to_numeric(bnp, errors="coerce")
    destination = table["discharge_code"].map(image["codes"])
    out = pd.DataFrame(
        {
            "age_group": np.searchsorted(r["ages"], table["age"].to_numpy(), side="right"),
            "prior_admissions": table["prior_admissions"],
            "stay_days": stay,
            "creatinine": creatinine,
            "sodium": sodium,
            "albumin": albumin.fillna(USUAL_ALBUMIN),
            "goes_to_nursing": destination == "nursing",
            "goes_to_home_care": destination == "home_care",
            "heart": table["diagnosis"] == "heart",
            "kidney": table["diagnosis"] == "kidney",
            "bnp_high": bnp.fillna(0) > 900,
        },
        index=table.index,
    )
    if release == "fc1":
        out["weekend"] = table["weekend"]
    if release == "fc5":
        out["hemoglobin_low"] = table["hemoglobin"] < 11
    out = out.astype("float64")
    return out if inputs is None else out[inputs]


def fingerprint(release: str) -> str:
    """Fingerprint of a release: this file and the release's settings."""
    import hashlib

    body = Path(__file__).read_bytes() + repr(sorted(RELEASES[release].items())).encode()
    return "sha256:" + hashlib.sha256(body).hexdigest()
