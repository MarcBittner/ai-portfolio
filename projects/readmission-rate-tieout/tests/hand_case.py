"""Ten stays, small enough to work out on paper. Period October 2026, 30 day window.

Clarity, index discharges: 1 (returns as 2), 2, 4, 5, 6, 7, 8      -> 1 of 7
Report as written: 1 twice, 2, 3, 5 (planned return), 6, 9, 10     -> 3 of 8
"""

from datetime import datetime

from readmit_tieout.store import Dataset, LoadRun, Store

A, B = 10, 20


def stay(csn, pat, dep, admit, disch, **over):
    row = {
        "PAT_ENC_CSN_ID": csn,
        "PAT_ID": pat,
        "HSP_ACCOUNT_ID": 9000 + csn,
        "DEPARTMENT_ID": dep,
        "ADT_PAT_CLASS_C": 101,
        "ADMIT_CONF_STAT_C": 1,
        "HOSP_ADMSN_TYPE_C": 1,
        "DISCH_DISP_C": 1,
        "HOSP_ADMSN_TIME": datetime.fromisoformat(admit),
        "HOSP_DISCH_TIME": datetime.fromisoformat(disch),
        "UPDATE_DATE": datetime(2026, 11, 5, 9),
    }
    return row | over


GAP = datetime(2026, 10, 21, 15)


def clarity_stays():
    return [
        stay(1, "P1", A, "2026-10-01 08:00", "2026-10-05 11:00"),
        stay(2, "P1", A, "2026-10-20 09:00", "2026-10-23 12:00"),
        stay(3, "P2", A, "2026-09-27 09:00", "2026-09-30 20:00"),
        stay(4, "P3", B, "2026-10-28 09:00", "2026-10-31 19:30"),
        stay(5, "P4", B, "2026-10-07 09:00", "2026-10-10 12:00"),
        stay(6, "P4", B, "2026-10-25 09:00", "2026-10-28 12:00", HOSP_ADMSN_TYPE_C=3),
        stay(7, "P5", B, "2026-10-09 09:00", "2026-10-12 12:00"),
        stay(8, "P6", A, "2026-10-19 09:00", "2026-10-21 12:00", UPDATE_DATE=GAP),
        stay(9, "P7", A, "2026-10-18 09:00", "2026-10-20 12:00", ADT_PAT_CLASS_C=104, UPDATE_DATE=GAP),
    ]


def make_store(extra=(), extra_wh=(), test_patients=()):
    clarity = clarity_stays() + list(extra)
    wh = [dict(r) for r in clarity if r["PAT_ENC_CSN_ID"] != 8]
    for r in wh:
        if r["PAT_ENC_CSN_ID"] == 9:
            r["ADT_PAT_CLASS_C"] = 101
    wh += [stay(10, "P8", A, "2026-10-05 09:00", "2026-10-08 12:00"), *extra_wh]

    def children(rows):
        atnd = [(r["PAT_ENC_CSN_ID"], 1, "S1") for r in rows] + [(1, 2, "S2")]
        dx = [(r["HSP_ACCOUNT_ID"], 1, 500) for r in rows if r["PAT_ENC_CSN_ID"] != 7]
        return atnd, dx

    ca, cd = children(clarity)
    wa, wd = children(wh)
    shared = {
        "PATIENT_3": [(p, "Y" if p in test_patients else "N") for p in sorted({r["PAT_ID"] for r in clarity + wh})],
        "CLARITY_DEP": [(A, "UNIT A"), (B, "UNIT B")],
        "CLARITY_SER": [("S1", "ATTENDING 1"), ("S2", "ATTENDING 2")],
        "CLARITY_EDG": [(500, "HEART FAILURE")],
    }
    runs = [
        LoadRun(datetime(2026, 10, 21, 1), datetime(2026, 8, 1), datetime(2026, 10, 21, 1), "SUCCESS"),
        LoadRun(datetime(2026, 10, 22, 1), datetime(2026, 10, 21, 1), datetime(2026, 10, 22, 1), "FAILED"),
        LoadRun(datetime(2026, 12, 9, 1), datetime(2026, 10, 22, 1), datetime(2026, 12, 9, 1), "SUCCESS"),
    ]
    return Store(Dataset(clarity, ca, cd, shared), Dataset(wh, wa, wd, shared), runs, datetime(2026, 12, 9, 1))
