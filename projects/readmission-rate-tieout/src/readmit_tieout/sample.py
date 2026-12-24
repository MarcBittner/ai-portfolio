"""An invented hospital, 1 August to 9 December 2026, with the faults of a normal month planted in October."""

import random
from datetime import datetime, timedelta

from .store import Dataset, LoadRun, Store

AS_OF = datetime(2026, 12, 9, 1)
UNITS = {
    1101: "3 MAIN SURGERY",
    1102: "4 NORTH CARDIOLOGY",
    1103: "5 EAST GENERAL MEDICINE",
    1104: "6 WEST ORTHOPEDICS",
    1105: "7 SOUTH PULMONARY",
    1106: "8 NORTH NEUROLOGY",
}
RETURN_RATE = {1101: 0.10, 1102: 0.17, 1103: 0.17, 1104: 0.08, 1105: 0.18, 1106: 0.11}
DIAGNOSES = [
    (501, "HEART FAILURE"),
    (502, "PNEUMONIA"),
    (503, "COPD EXACERBATION"),
    (504, "HIP FRACTURE"),
    (505, "ISCHEMIC STROKE"),
    (506, "SEPSIS"),
    (507, "BOWEL OBSTRUCTION"),
]
FAILED_CHANGE = datetime(2026, 10, 21, 16, 40)


class Builder:
    def __init__(self):
        self.rng = random.Random(30)
        self.clarity, self.warehouse = [], []
        self.attendings, self.diagnoses = [], []
        self.wh_attendings, self.wh_diagnoses = [], []
        self.patients = {}
        self.next_csn = 700_100_001

    def patient(self, test="N"):
        pat = f"Z{100001 + len(self.patients)}"
        self.patients[pat] = test
        return pat

    def stay(self, pat, dep, admit, disch, attendings=1, coded=True, where="both", old=None, **over):
        csn = self.next_csn
        self.next_csn += self.rng.randint(3, 40)
        row = {
            "PAT_ENC_CSN_ID": csn,
            "PAT_ID": pat,
            "HSP_ACCOUNT_ID": csn - 400_000_000,
            "DEPARTMENT_ID": dep,
            "ADT_PAT_CLASS_C": 101,
            "ADMIT_CONF_STAT_C": 1,
            "HOSP_ADMSN_TYPE_C": self.rng.choice([1, 1, 2]),
            "DISCH_DISP_C": self.rng.choice([1, 1, 1, 3, 6]),
            "HOSP_ADMSN_TIME": admit,
            "HOSP_DISCH_TIME": disch,
            # The last change is the coding of the account, a few days after discharge.
            "UPDATE_DATE": disch + timedelta(days=self.rng.randint(3, 6), minutes=self.rng.randint(0, 200)),
        } | over
        atnd = [(csn, i, f"S{self.rng.randint(1, 24):03d}") for i in range(1, attendings + 1)]
        lines = self.rng.randint(2, 6) if coded else 0
        dx = [(row["HSP_ACCOUNT_ID"], i, self.rng.choice(DIAGNOSES)[0]) for i in range(1, lines + 1)]
        if where != "warehouse":
            self.clarity.append(row)
            self.attendings += atnd
            self.diagnoses += dx
        if where != "clarity":
            self.warehouse.append(row | (old or {}))
            self.wh_attendings += atnd
            self.wh_diagnoses += dx
        return csn

    def span(self, day, hour=None):
        """An admission that ends on this day, by default in the daytime."""
        disch = day.replace(hour=hour or self.rng.randint(9, 16), minute=self.rng.randint(0, 59))
        admit = disch - timedelta(days=self.rng.randint(2, 6), hours=self.rng.randint(1, 6))
        return admit, disch

    def background(self):
        rng, first = self.rng, datetime(2026, 8, 1)
        for _ in range(1560):
            dep = rng.choice(list(UNITS))
            admit, disch = self.span(first + timedelta(days=rng.randint(0, 125)))
            if disch >= AS_OF:
                continue
            pat = self.patient("Y" if rng.random() < 0.008 else "N")
            returns = rng.random() < RETURN_RATE[dep]
            over = {}
            roll = rng.random()
            if roll < 0.03:
                over["DISCH_DISP_C"] = 20
            elif roll < 0.05:
                over["DISCH_DISP_C"] = rng.choice([2, 7])
            elif roll < 0.10:
                over["ADT_PAT_CLASS_C"] = rng.choice([103, 104])
            elif roll < 0.115:
                over["ADMIT_CONF_STAT_C"] = 3
            handed_over = rng.random() < (0.45 if returns else 0.13)
            self.stay(pat, dep, admit, disch, attendings=rng.choice([2, 2, 3]) if handed_over else 1, **over)
            if over.get("DISCH_DISP_C") == 20 or not (returns or rng.random() < 0.05):
                continue
            days = rng.randint(3, 27) if returns else rng.randint(36, 70)
            back = disch + timedelta(days=days, hours=rng.randint(0, 5))
            out = (back + timedelta(days=rng.randint(2, 6))).replace(hour=rng.randint(9, 16))
            if out < AS_OF:
                planned = {"HOSP_ADMSN_TYPE_C": 3} if disch.month != 10 and rng.random() < 0.1 else {}
                self.stay(pat, dep, back, out, attendings=rng.choice([1, 1, 2]), **planned)

    def october_faults(self):
        day = lambda month, d: datetime(2026, month, d)
        # Evening discharges on both month ends: UTC moves four in and three out.
        for dep in (1104, 1104, 1101, 1101):
            self.stay(self.patient(), dep, *self.span(day(9, 30), hour=self.rng.randint(19, 22)))
        for dep, back in ((1105, True), (1103, False), (1106, False)):
            pat = self.patient()
            self.stay(pat, dep, *self.span(day(10, 31), hour=self.rng.randint(19, 22)))
            if back:
                self.stay(pat, dep, datetime(2026, 11, 12, 10), datetime(2026, 11, 16, 11))
        # Accounts still held in coding: no diagnosis row, so an inner join drops the stay.
        for d, back in ((6, True), (13, True), (19, True), (26, False)):
            pat = self.patient()
            self.stay(pat, 1102, *self.span(day(10, d)), coded=False)
            if back:
                self.stay(
                    pat, 1102, day(10, d) + timedelta(days=12, hours=9), day(10, d) + timedelta(days=15, hours=12)
                )
        # Staged joint surgery: the second admission was planned.
        for d in (2, 7, 9, 14, 20):
            pat = self.patient()
            self.stay(pat, 1104, *self.span(day(10, d)))
            again = day(10, d) + timedelta(days=18, hours=7)
            self.stay(pat, 1104, again, again + timedelta(days=3, hours=5), HOSP_ADMSN_TYPE_C=3)
        # Discharged on the day whose load failed. Nothing changed later, so no later run picked them up.
        for back in (True, False):
            pat = self.patient()
            self.stay(pat, 1103, *self.span(day(10, 21)), where="clarity", UPDATE_DATE=FAILED_CHANGE)
            if back:
                self.stay(pat, 1103, datetime(2026, 11, 3, 10), datetime(2026, 11, 6, 11))
        # Status review the same day moved three loaded stays from inpatient to observation.
        for d in (17, 18, 19):
            self.stay(
                self.patient(),
                1105,
                *self.span(day(10, d)),
                ADT_PAT_CLASS_C=104,
                UPDATE_DATE=FAILED_CHANGE + timedelta(minutes=d),
                old={"ADT_PAT_CLASS_C": 101, "UPDATE_DATE": day(10, d) + timedelta(hours=20)},
            )
        # Duplicate encounters merged away in Clarity.
        for d in (8, 15):
            self.stay(self.patient(), 1101, *self.span(day(10, d)), where="warehouse")


def load_runs():
    runs, start = [], datetime(2026, 8, 1, 1)
    while start <= AS_OF:
        status = "FAILED" if start == datetime(2026, 10, 22, 1) else "SUCCESS"
        runs.append(LoadRun(start, start - timedelta(days=1), start, status))
        start += timedelta(days=1)
    return runs


def build_store() -> Store:
    b = Builder()
    b.background()
    b.october_faults()
    shared = {
        "PATIENT_3": list(b.patients.items()),
        "CLARITY_DEP": list(UNITS.items()),
        "CLARITY_SER": [(f"S{i:03d}", f"ATTENDING {i:03d}") for i in range(1, 25)],
        "CLARITY_EDG": DIAGNOSES,
    }
    return Store(
        Dataset(b.clarity, b.attendings, b.diagnoses, shared),
        Dataset(b.warehouse, b.wh_attendings, b.wh_diagnoses, shared),
        load_runs(),
        AS_OF,
    )
