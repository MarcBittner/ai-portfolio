"""Set the search's limit on 100 practice cases, then count what each choice does on 100 others."""

import numpy as np

from gaugetrace import practice, search

CHOICES = ("last_good", "earliest", "likely")


def set_limit(cases) -> float:
    """The smallest strength that accuses the gauge in at most one of the cases where none moved."""
    strengths = sorted(
        search.find(c.diff_base, c.diff).strength for c in cases if c.kind == "check_piece_changed")
    return float(strengths[-2])


def start_for(choice: str, verdict: search.Verdict) -> int | None:
    """The first doubted day of the period; None when the gauge is not accused."""
    if choice == "last_good" or verdict.kind == "cannot_tell":
        return 0
    if verdict.kind == "check_piece_changed":
        return None
    return verdict.start.earliest if choice == "earliest" else verdict.start.day


def score_case(case: practice.Case, start: int | None) -> dict:
    if start is None:
        retest = np.zeros(len(case.measured), dtype=bool)
    else:
        worst = case.measured - (case.low + practice.UNCERTAINTY)
        retest = (case.test_day >= start) & (worst < -case.limit)
    # Really bad: outside its limit, and tested while the gauge was off.
    bad = (case.true_error < -case.limit) & case.gauge_was_off
    return {
        "missed_bad": int((bad & ~retest).sum()),
        "good_tested": int((~bad & retest).sum()),
        "bad_total": int(bad.sum()),
        "accused": int(start is not None and case.kind == "check_piece_changed"),
    }


def run() -> dict:
    tune, shown = practice.case_sets()
    clear = set_limit(tune)
    table = {c: {k: {} for k in practice.KINDS} for c in CHOICES}
    verdicts = {k: {"found": 0, "check_piece_changed": 0, "cannot_tell": 0} for k in practice.KINDS}
    for case in shown:
        verdict = search.judge(case.diff_base, case.diff, case.common_base, case.common, clear)
        verdicts[case.kind][verdict.kind] += 1
        for choice in CHOICES:
            cell = table[choice][case.kind]
            cell["cases"] = cell.get("cases", 0) + 1
            for key, value in score_case(case, start_for(choice, verdict)).items():
                cell[key] = cell.get(key, 0) + value
    return {"clear": clear, "table": table, "verdicts": verdicts, "set_on": len(tune), "shown": len(shown)}
