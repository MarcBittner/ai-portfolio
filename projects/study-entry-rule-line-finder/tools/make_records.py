"""Writes data/records.json and data/labels.json. Every patient here is made up.

Each case changes one or two things in a record that would otherwise fit. The label beside it is the
answer a person reading that record should give. Labels were written before the matching code.
"""
import json
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "src" / "linefinder" / "data"


def obs(date, code, value, unit):
    return {"date": date, "kind": "Observation", "code": code, "value": value, "unit": unit}


def dx(date, code, onset=None):
    return {"date": date, "kind": "Condition", "code": code, "onset": onset}


def med(date, drug, status, ended=None):
    return {"date": date, "kind": "MedicationStatement", "drug": drug, "status": status, "ended": ended}


def note(date, text):
    return {"date": date, "kind": "Note", "text": text}


def no_mi(date):
    return {"date": date, "kind": "Condition", "code": "mi", "refuted": True}


def never(date):
    return med(date, "glp1", "never")


def base(i):
    day = f"{10 + i % 17:02d}"
    return {
        "dx": [dx(f"{2018 + i % 6}-0{1 + i % 8}-{day}", "t2d")],
        "hba1c_old": [obs(f"{y}-0{2 + (i + y) % 7}-{day}", "hba1c", round(7.4 + (i + y) % 9 / 5, 1), "%")
                      for y in (2023, 2024, 2025)],
        "hba1c": [obs(f"2026-11-{day}", "hba1c", round(7.5 + i % 11 / 5, 1), "%")],
        "ldl": [obs(f"2026-{'05' if i % 3 else '10'}-{day}", "ldl", 82 + i * 7 % 60, "mg/dL")],
        "egfr": [obs(f"2026-10-{day}", "egfr", 55 + i * 11 % 40, "mL/min/1.73m2")],
        "bmi": [obs(f"2026-09-{day}", "bmi", round(27 + i * 3 % 13 + i % 10 / 10, 1), "kg/m2")],
        "metformin": [med(f"2026-11-{day}", "metformin", "taking")],
        "glp1": [never(f"2026-11-{day}")],
        "heart": [no_mi(f"2026-11-{day}")],
        "notes": [],
    }


def hba(date, value, unit="%"):
    return [obs(date, "hba1c", value, unit)]


NOV = "2026-11-18"
# (born, expected, why, changes). None as born means a birth date derived from the number.
CASES = [
    # 1-16 fit
    (None, "fits", "all rules met by recent lines", {}),
    (None, "fits", "all rules met by recent lines", {"notes": [note(NOV, "Routine visit. Feeling well, walks most days.")]}),
    (None, "fits", "64 mmol/mol is 8.0 percent", {"hba1c": hba("2026-11-12", 64, "mmol/mol")}),
    (None, "fits", "2.6 mmol/L is about 101 mg/dL", {"ldl": [obs("2026-10-21", "ldl", 2.6, "mmol/L")]}),
    (None, "fits", "GLP-1 stopped in 2024, checked this year", {"glp1": [med(NOV, "semaglutide", "stopped", "2024-08")]}),
    (None, "fits", "spring ended before the six months began",
     {"glp1": [], "notes": [note("2026-11-09", "Stopped semaglutide in spring because of nausea. Has not restarted.")]}),
    (None, "fits", "heart attack in 2019, none since",
     {"heart": [dx("2026-11-18", "mi", "2019-05"), no_mi("2026-11-18")]}),
    (None, "fits", "the heart attack was the mother's",
     {"notes": [note(NOV, "Her mother had a heart attack at 60. Patient has no chest pain.")]}),
    (None, "fits", "a heart attack was ruled out",
     {"notes": [note(NOV, "Chest pain in August was checked at the emergency room: heart attack ruled out, it was reflux.")]}),
    (None, "fits", "a plan to start is not a start",
     {"notes": [note(NOV, "We talked about starting Ozempic next month. Not on it yet.")]}),
    (None, "fits", "the only no-heart-attack line is a note",
     {"heart": [], "notes": [note(NOV, "Reviewed history today. No history of heart attack.")]}),
    (None, "fits", "the only never-used line is a note",
     {"glp1": [], "notes": [note(NOV, "Has never used any weekly injection for sugar or weight, including Ozempic.")]}),
    (None, "fits", "3.4 mmol/L is about 131 mg/dL", {"ldl": [obs("2026-08-05", "ldl", 3.4, "mmol/L")]}),
    (None, "fits", "LDL from February is inside 365 days", {"ldl": [obs("2026-02-11", "ldl", 110, "mg/dL")]}),
    ("1951-01-05", "fits", "75 years old on screening day", {}),
    (None, "fits", "HbA1c dated 89 days before screening", {"hba1c": hba("2026-10-07", 7.0)}),
    # 17-36 does not fit
    ("1948-03-02", "not_fit", "older than 75", {}),
    ("1990-06-14", "not_fit", "younger than 40", {}),
    (None, "not_fit", "type 1 diabetes", {"dx": [dx("2015-04-02", "t1d")]}),
    (None, "not_fit", "prediabetes only", {"dx": [dx("2026-11-18", "prediabetes")]}),
    (None, "not_fit", "recent HbA1c below 7.0", {"hba1c": hba("2026-11-20", 6.4)}),
    (None, "not_fit", "recent HbA1c above 10.5", {"hba1c": hba("2026-11-20", 11.8)}),
    (None, "not_fit", "98 mmol/mol is 11.1 percent", {"hba1c": hba("2026-11-03", 98, "mmol/mol")}),
    (None, "not_fit", "1.5 mmol/L is about 58 mg/dL", {"ldl": [obs("2026-09-30", "ldl", 1.5, "mmol/L")]}),
    (None, "not_fit", "eGFR below 45", {"egfr": [obs("2026-11-02", "egfr", 38, "mL/min/1.73m2")]}),
    (None, "not_fit", "BMI below 25", {"bmi": [obs("2026-11-02", "bmi", 22.4, "kg/m2")]}),
    (None, "not_fit", "takes a GLP-1 medicine now", {"glp1": [med(NOV, "semaglutide", "taking")]}),
    (None, "not_fit", "GLP-1 stopped in October", {"glp1": [med(NOV, "dulaglutide", "stopped", "2026-10-02")]}),
    (None, "not_fit", "a note says a GLP-1 was started last month",
     {"glp1": [], "notes": [note("2026-11-23", "Started semaglutide last month from a weight clinic in the next county.")]}),
    (None, "not_fit", "heart attack in May 2026", {"heart": [dx("2026-06-02", "mi", "2026-05-19")]}),
    (None, "not_fit", "a note reports a heart attack in August",
     {"heart": [], "notes": [note("2026-10-14", "Was admitted in August with a heart attack at another hospital.")]}),
    (None, "not_fit", "52 mmol/mol is 6.9 percent", {"hba1c": hba("2026-11-12", 52, "mmol/mol")}),
    ("1946-09-09", "not_fit", "too old, whatever the missing HbA1c would show", {"hba1c": [], "hba1c_old": []}),
    (None, "not_fit", "BMI below 25, whatever the GLP-1 history is",
     {"bmi": [obs("2026-11-02", "bmi", 23.0, "kg/m2")], "glp1": []}),
    (None, "not_fit", "a later note shows a GLP-1 in use",
     {"glp1": [never("2026-02-03")], "notes": [note("2026-11-30", "Still on her weekly dulaglutide, no side effects.")]}),
    (None, "not_fit", "GLP-1 stopped in September",
     {"glp1": [], "notes": [note("2026-11-16", "She stopped liraglutide in September because of cost.")]}),
    # 37-60 a nurse must look
    (None, "nurse", "last HbA1c is more than a year old", {"hba1c": hba("2025-11-12", 8.1)}),
    (None, "nurse", "no HbA1c at all", {"hba1c": [], "hba1c_old": []}),
    (None, "nurse", "HbA1c is 91 days old", {"hba1c": hba("2026-10-05", 8.2)}),
    (None, "nurse", "no LDL", {"ldl": []}),
    (None, "nurse", "eGFR is older than 180 days", {"egfr": [obs("2026-05-20", "egfr", 72, "mL/min/1.73m2")]}),
    (None, "nurse", "no BMI", {"bmi": []}),
    (None, "nurse", "nothing says whether a GLP-1 was used", {"glp1": []}),
    (None, "nurse", "summer runs across the six month line",
     {"glp1": [], "notes": [note("2026-11-05", "Stopped the semaglutide over the summer.")]}),
    (None, "nurse", "no date for stopping",
     {"glp1": [], "notes": [note(NOV, "Was on Ozempic for a while, stopped a while back.")]}),
    (None, "nurse", "heart attack mentioned without a date",
     {"heart": [], "notes": [note(NOV, "Says he had a heart attack some years ago, no records here.")]}),
    (None, "nurse", "nothing says whether there was a heart attack", {"heart": []}),
    (None, "nurse", "type of diabetes is not stated",
     {"dx": [], "notes": [note(NOV, "Has had sugar problems for years and takes metformin.")]}),
    (None, "nurse", "the only never-used line is older than a year", {"glp1": [never("2025-08-19")]}),
    (None, "nurse", "July 2026 runs across the six month line", {"glp1": [med(NOV, "semaglutide", "stopped", "2026-07")]}),
    (None, "nurse", "recent HbA1c is only in a note",
     {"hba1c": hba("2025-12-01", 7.9), "notes": [note("2026-12-08", "Brought a paper from an outside lab: A1c was 8.3 last week.")]}),
    (None, "nurse", "note and medicine list disagree",
     {"glp1": [never("2026-11-20")], "notes": [note("2026-10-08", "Uses a weekly Ozempic shot, says it is going well.")]}),
    (None, "nurse", "an unnamed weekly injection",
     {"glp1": [never("2026-02-10")], "notes": [note(NOV, "Gets a weekly injection from a weight clinic and does not know its name.")]}),
    (None, "nurse", "ran out, date unknown",
     {"glp1": [], "notes": [note(NOV, "Ran out of her semaglutide and is not sure when.")]}),
    (None, "nurse", "a newer note reports a much higher HbA1c",
     {"hba1c": hba("2026-10-15", 8.0), "notes": [note("2026-12-10", "Says the repeat A1c at the county lab was 11.2 last week.")]}),
    (None, "nurse", "a weekly shot again since August, drug not named",
     {"glp1": [med("2026-03-02", "semaglutide", "stopped", "2025-06")],
      "notes": [note(NOV, "Back on her weekly shot since August, happy with it.")]}),
    (None, "nurse", "January 2026 runs across the twelve month line",
     {"heart": [dx("2026-11-18", "mi", "2026-01"), no_mi("2025-06-01")]}),
    (None, "nurse", "'last January' runs across the twelve month line",
     {"heart": [], "notes": [note("2026-12-02", "Reports a heart attack last January while visiting family.")]}),
    (None, "nurse", "LDL is only 'fine' in a note",
     {"ldl": [], "notes": [note(NOV, "Cholesterol was fine at the health fair.")]}),
    (None, "nurse", "every lab is from 2024",
     {"hba1c": hba("2024-10-02", 8.4), "hba1c_old": [], "ldl": [obs("2024-10-02", "ldl", 104, "mg/dL")],
      "egfr": [obs("2024-10-02", "egfr", 66, "mL/min/1.73m2")], "bmi": [obs("2024-10-02", "bmi", 31.2, "kg/m2")]}),
]


def main():
    records, labels = [], {}
    for i, (born, expected, why, changes) in enumerate(CASES, 1):
        parts = base(i)
        parts.update(changes)
        lines = sorted((line for group in parts.values() for line in group), key=lambda x: x["date"])
        pid = f"P-{i:02d}"
        records.append({"id": pid, "sex": "F" if i % 2 else "M",
                        "born": born or f"{1955 + i * 7 % 28}-{1 + i % 12:02d}-{1 + i % 27:02d}",
                        "lines": [{"n": n, **line} for n, line in enumerate(lines, 1)]})
        labels[pid] = {"label": expected, "why": why}
    # Notes that say "her" or "he" must sit on a record of that sex.
    for record in records:
        text = " ".join(x.get("text", "") for x in record["lines"]).lower()
        words = set(text.replace(".", " ").replace(",", " ").split())
        if words & {"her", "she"}:
            record["sex"] = "F"
        elif "he" in words:
            record["sex"] = "M"
    OUT.mkdir(exist_ok=True)
    (OUT / "records.json").write_text(json.dumps(records, indent=1) + "\n")
    (OUT / "labels.json").write_text(json.dumps(labels, indent=1) + "\n")
    print(len(records), {v: sum(1 for x in labels.values() if x["label"] == v) for v in ("fits", "not_fit", "nurse")})


main()
