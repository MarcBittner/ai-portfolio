"""A model proposes which column is which for an unmapped source. Code tests the proposal on every row."""
import json
import os
import re
import urllib.request
from datetime import date, datetime

from . import pipeline

DATE_FORMATS = ["%m/%d/%Y", "%Y-%m-%d", "%d-%b-%Y"]
TIME_FORMATS = ["%m/%d/%Y %H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%d-%b-%Y %H:%M"]
MEANING = {
    "patient_id": "the patient's record number", "birth_date": "the patient's date of birth",
    "appt_at": "when the appointment takes place", "booked_at": "when the appointment was booked",
    "status": "what happened (kept, missed, cancelled, pending)", "reminder_arm": "which reminder text was sent",
    "provider": "the clinician",
}
SYSTEM = ("You map columns of a clinic appointment export to warehouse fields. Reply with one JSON object only: "
          "keys are the warehouse fields, values are column names copied exactly from the list. Use each column once.")


def parse(value: str, formats: list[str]) -> datetime | None:
    for f in formats:
        try:
            return datetime.strptime(value.strip(), f)
        except ValueError:
            pass
    return None


def profile() -> tuple[list[str], list[dict]]:
    data = [r for _, r in pipeline.records("harbor")]
    return list(data[0]), data


def masked_samples(columns: list[str], data: list[dict], n: int = 4) -> list[dict]:
    """What the model is shown: names become NAME, long numbers lose their digits."""
    out = []
    for row in data[:n]:
        clean = {}
        for c in columns:
            v = row[c]
            if re.fullmatch(r"[A-Z][a-z]+ [A-Z][a-z]+", v):
                v = "NAME"
            elif re.fullmatch(r"[A-Z]?\d{4,}", v):
                v = re.sub(r"\d", "9", v)
            clean[c] = v
        out.append(clean)
    return out


def check(mapping: dict[str, str]) -> list[dict]:
    columns, data = profile()
    n = len(data)
    values = {f: [r.get(mapping.get(f, ""), "") for r in data] for f in pipeline.FIELDS}
    used = [mapping.get(f) for f in pipeline.FIELDS]
    today = date(2026, 6, 1)

    def share(flags) -> float:
        return round(100 * sum(flags) / n, 1)

    births = [parse(v, DATE_FORMATS) for v in values["birth_date"]]
    appts = [parse(v, TIME_FORMATS) for v in values["appt_at"]]
    booked = [parse(v, TIME_FORMATS) for v in values["booked_at"]]
    results = [
        ("patient_id", "Filled, and looks like a record number",
         share(bool(re.fullmatch(r"[A-Z]*\d{3,}", v)) for v in values["patient_id"])),
        ("birth_date", "A date in the past", share(b is not None and b.date() < today for b in births)),
        ("appt_at", "A date and time", share(a is not None for a in appts)),
        ("booked_at", "A date and time no later than the appointment",
         share(bool(b and a and b <= a) for a, b in zip(appts, booked))),
        ("status", "A known outcome code",
         share(v.strip().upper() in pipeline.STATUS_CODES for v in values["status"])),
        ("reminder_arm", "A known reminder code",
         share(v.strip().upper() in pipeline.ARM_CODES for v in values["reminder_arm"])),
        ("provider", "Few distinct values, as clinicians are",
         share(v.startswith("Dr") for v in values["provider"]) if len(set(values["provider"])) <= 40 else 0.0),
    ]
    out = []
    for field, rule, pct in results:
        column = mapping.get(field, "")
        ok = column in columns and used.count(column) == 1 and pct >= 98
        out.append({"field": field, "column": column, "rule": rule, "pass_pct": pct, "ok": ok})
    return out


def by_values() -> dict[str, str]:
    """No model: pick for each field the unused column whose values pass that field's test."""
    columns, _ = profile()
    chosen: dict[str, str] = {}
    for field in ["status", "reminder_arm", "birth_date", "provider", "patient_id", "booked_at", "appt_at"]:
        for column in columns:
            if column in chosen.values():
                continue
            trial = {**chosen, field: column}
            if field == "booked_at":
                others = [c for c in columns if c != column and c not in chosen.values()]
                if not any(_ok({**trial, "appt_at": o}, "booked_at") for o in others):
                    continue
            elif not _ok(trial, field):
                continue
            chosen[field] = column
            break
    return chosen


def _ok(mapping: dict[str, str], field: str) -> bool:
    return next(r["ok"] for r in check(mapping) if r["field"] == field)


def gateway(system: str, prompt: str, visitor: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 200, "temperature": 0}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor,
                 "user-agent": "clinic-appointment-warehouse"})
    with urllib.request.urlopen(req, timeout=40) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"], d.get("x_label") or d.get("x_tier") or "language model"


def propose(visitor: str = "", chat=gateway) -> dict:
    columns, data = profile()
    note = "No model is connected"
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        prompt = (f"Columns: {json.dumps(columns)}\nSample rows: {json.dumps(masked_samples(columns, data))}\n"
                  f"Warehouse fields: {json.dumps(MEANING)}")
        try:
            text, label = chat(SYSTEM, prompt, visitor)
            found = json.loads(text[text.index("{"): text.rindex("}") + 1])
            mapping = {f: str(found[f]) for f in pipeline.FIELDS if found.get(f) in columns}
            if mapping:
                return {"mapping": mapping, "source": label, "note": "", "checks": check(mapping)}
            note = "The model named no real column"
        except (OSError, RuntimeError, KeyError, ValueError, TypeError, AttributeError):
            note = "The model did not give a usable answer"
    mapping = by_values()
    return {"mapping": mapping, "source": "Value-profile rules (no model)", "note": note, "checks": check(mapping)}
