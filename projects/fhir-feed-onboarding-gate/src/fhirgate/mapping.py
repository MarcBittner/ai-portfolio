"""Column mapping: the model proposes, the sample values decide, a person approves."""

from __future__ import annotations

import csv
import io
import re

from . import llm
from .fields import FIELDS, fits

SYNONYMS = {
    "Patient.identifier": ["member_id", "memberid", "mrn", "subscriber_id"],
    "Patient.name.family": ["last_name", "lname", "surname"],
    "Patient.name.given": ["first_name", "fname"],
    "Patient.birthDate": ["date_of_birth", "dob", "birth_date"],
    "Patient.gender": ["gender", "sex"],
    "Claim.identifier": ["claim_id", "claim_number"],
    "Claim.billablePeriod.start": ["service_date", "dos", "date_of_service"],
    "Claim.provider.npi": ["billing_npi", "npi", "provider_npi"],
    "Claim.diagnosis.code": ["icd10", "diagnosis_code", "dx"],
    "Claim.item.productOrService": ["cpt", "procedure_code"],
    "Claim.total": ["billed", "billed_amount", "charge_amount"],
    "Claim.payment.amount": ["paid", "paid_amount"],
}
THRESHOLD = 0.6
SYSTEM = ("You map health plan claim file columns to FHIR fields. Answer with one line per column, "
          "'column=field', using only fields from the list. No other words.")


def parse_csv(text: str) -> tuple[list[str], list[dict]]:
    rows = list(csv.DictReader(io.StringIO(text.strip())))
    cols = list(rows[0].keys()) if rows else []
    return cols, [{k: (v or "").strip() for k, v in r.items() if k} for r in rows]


def rules(cols: list[str]) -> dict[str, str]:
    lookup = {s: f for f, names in SYNONYMS.items() for s in names}
    return {c: lookup[c.lower()] for c in cols if c.lower() in lookup}


def prompt_for(cols: list[str], rows: list[dict]) -> str:
    fields = "\n".join(f"{f} ({d})" for f, (d, _) in FIELDS.items())
    lines = "\n".join(f"{c}: {rows[0].get(c, '')}, {rows[min(1, len(rows) - 1)].get(c, '')}" for c in cols)
    return f"Fields:\n{fields}\n\nColumns with sample values:\n{lines}"


def parse_answer(text: str, cols: list[str]) -> dict[str, str]:
    known = {c.lower(): c for c in cols}
    names = {f.lower(): f for f in FIELDS}
    out: dict[str, str] = {}
    for line in text.splitlines():
        m = re.match(r"\W*([A-Za-z0-9_]+)\W*(?:=|->|:)\W*([A-Za-z.]+)", line)
        if m and m[1].lower() in known and m[2].lower().rstrip(".") in names:
            out[known[m[1].lower()]] = names[m[2].lower().rstrip(".")]
    return out


def resolve(cols: list[str], rows: list[dict], model: dict[str, str]) -> list[dict]:
    """Each target field is used once. Order of trust: model (if values fit), synonym table, value shape."""
    by_rule = rules(cols)
    used: set[str] = set()
    picked: dict[str, tuple[str, str]] = {}
    rejected: dict[str, str] = {}

    def values(c: str) -> list[str]:
        return [r.get(c, "") for r in rows]

    for source, proposal in (("model", model), ("synonym table", by_rule)):
        for c in cols:
            f = proposal.get(c)
            if c in picked or not f or f in used:
                continue
            share = fits(f, values(c))
            if share >= THRESHOLD:
                picked[c] = (f, source)
                used.add(f)
            else:
                rejected[c] = f"{source} said {f}, but only {share:.0%} of values pass its check"
    for c in cols:
        if c in picked:
            continue
        options = [f for f in FIELDS if f not in used and fits(f, values(c)) >= THRESHOLD]
        if len(options) == 1:
            picked[c] = (options[0], "value shape")
            used.add(options[0])
    out = []
    for c in cols:
        f, source = picked.get(c, (None, "unmapped"))
        out.append({"column": c, "sample": rows[0].get(c, ""), "field": f, "source": source,
                    "model_said": model.get(c), "fit": round(fits(f, values(c)), 2) if f else None,
                    "note": rejected.get(c)})
    return out


def propose(text: str, visitor: str, use_model: bool = True) -> dict:
    cols, rows = parse_csv(text)
    answer = llm.chat(SYSTEM, prompt_for(cols, rows), visitor, 220) if use_model else \
        {"text": "", "tier": None, "label": None, "error": "model not asked"}
    model = parse_answer(answer["text"], cols)
    note = answer["error"] or (None if model else "model answer had no usable lines")
    return {"columns": resolve(cols, rows, model), "tier": answer["tier"], "label": answer["label"],
            "model_note": note}
