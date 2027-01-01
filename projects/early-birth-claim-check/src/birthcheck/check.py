"""The check of one plan under one definition of a member: the code the page, the tests and the years call."""

import pandas as pd

from birthcheck import compare, report

SEED = 1
FEE = 1300.0  # the program's made-up fee for each member
LAST_QUARTER_END = pd.Timestamp("2026-09-30")


def last_quarter_claim(frame: pd.DataFrame) -> dict:
    """What last quarter's report said: members from the first talk, births up to 30 September."""
    then = frame[frame["end_date"] <= LAST_QUARTER_END].reset_index(drop=True)
    return compare.last_quarters_way(then, SEED)


def plan_check(frame: pd.DataFrame, claim: float) -> dict:
    result = compare.week_by_week(frame, SEED)
    name, gap = max(result["gaps"].items(), key=lambda kv: abs(kv[1]))
    result["worst"] = (name, abs(gap))
    result["verdict"] = report.verdict(result["low"], result["high"], claim, abs(gap))
    return result
