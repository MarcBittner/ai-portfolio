"""Two versions of a rule-based reader. No language model."""

import re

A1C = re.compile(r"(?:HbA1c|A1c)\s*:?\s*(\d+(?:\.\d+)?)\s*(mmol/mol|%)?")
DIABETES = re.compile(r"diabetes", re.I)
NOT_THE_PATIENT = re.compile(r"(no history of|denies|no evidence of|family history:[^.]*)\s*$", re.I)


def extract(text: str, version: int) -> dict[str, object]:
    out: dict[str, object] = {"hba1c": None, "hba1c_span": None, "diabetes": False, "diabetes_span": None}
    m = A1C.search(text)
    if m:
        value = float(m.group(1))
        if version >= 2 and m.group(2) == "mmol/mol":
            value = round(value / 10.929 + 2.15, 1)
        out["hba1c"], out["hba1c_span"] = value, m.span()
    for d in DIABETES.finditer(text):
        if version >= 2 and NOT_THE_PATIENT.search(text[: d.start()]):
            continue
        out["diabetes"], out["diabetes_span"] = True, d.span()
        break
    return out
