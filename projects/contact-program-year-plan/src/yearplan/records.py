"""Reads the five record files of one college. Nothing here knows where the true lists are."""

from pathlib import Path

import pandas as pd

NAMES = ("programs", "providers", "signins", "files_sent", "work_lists")


def load(folder):
    folder = Path(folder)
    return {name: pd.read_csv(folder / f"{name}.csv", keep_default_na=False) for name in NAMES}


def last_months(records, first_month):
    """The same records with sign-ins and sent files older than first_month left out."""
    cut = dict(records)
    for name in ("signins", "files_sent"):
        cut[name] = records[name][records[name]["month"] >= first_month]
    return cut
