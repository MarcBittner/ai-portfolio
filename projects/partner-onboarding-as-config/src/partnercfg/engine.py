"""One engine for every partner. Anything that differs between partners lives in its YAML file."""

from __future__ import annotations

import csv
import io
import json
from datetime import date, datetime, timedelta

import yaml

REQUIRED = ["member_id", "employer", "hire_date", "employment", "state", "pet_species", "pet_age"]
OPTIONAL = ["division"]
PRODUCTS = ["wellness", "accident_illness", "telehealth"]
EMPLOYMENT = ["full_time", "part_time", "contractor"]
RULES = {"employment", "min_tenure_days", "max_pet_age", "exclude_states", "species"}
SECTIONS = {"partner", "file", "fields", "values", "group", "renewal", "eligibility"}
MAX_ROWS = 500


def load_config(text: str) -> tuple[dict, list[str]]:
    try:
        cfg = yaml.safe_load(text)
    except yaml.YAMLError as e:
        mark = getattr(e, "problem_mark", None)
        return {}, [f"not valid YAML{f' (line {mark.line + 1})' if mark else ''}"]
    if not isinstance(cfg, dict):
        return {}, ["config must be a mapping"]
    return cfg, validate(cfg)


def _section(cfg: dict, name: str, errors: list[str]) -> dict:
    v = cfg.get(name)
    if v is None:
        return {}
    if not isinstance(v, dict):
        errors.append(f"{name}: must be a mapping")
        return {}
    return v


def _strings(v) -> bool:
    return isinstance(v, list) and all(isinstance(x, str) for x in v)


def validate(cfg: dict) -> list[str]:
    errors: list[str] = []
    errors += [f"{k}: unknown section" for k in sorted(map(str, set(cfg) - SECTIONS))]
    errors += [f"{k}: missing section" for k in ["partner", "file", "fields", "renewal", "eligibility"] if k not in cfg]

    f = _section(cfg, "file", errors)
    if f.get("format") not in ("csv", "json"):
        errors.append("file.format: must be csv or json")
    delimiter = f.get("delimiter", ",")
    if f.get("format") == "csv" and not (isinstance(delimiter, str) and len(delimiter) == 1):
        errors.append("file.delimiter: must be one character")
    if not isinstance(f.get("date_format"), str):
        errors.append("file.date_format: required, for example %Y-%m-%d")

    fields = _section(cfg, "fields", errors)
    errors += [f"fields.{k}: unknown field" for k in sorted(map(str, set(fields) - set(REQUIRED + OPTIONAL)))]
    for k in REQUIRED:
        if not isinstance(fields.get(k), str) or fields[k] == "TODO":
            errors.append(f"fields.{k}: no source column")

    for k, v in _section(cfg, "values", errors).items():
        if not isinstance(v, dict):
            errors.append(f"values.{k}: must map file values to our values")

    levels = _section(cfg, "group", errors).get("levels", ["employer"])
    if not _strings(levels) or not set(levels) <= {"employer", "division"}:
        errors.append("group.levels: choose from employer, division")
    elif "division" in levels and "division" not in fields:
        errors.append("group.levels: division is listed but fields.division is not mapped")

    r = _section(cfg, "renewal", errors)
    if r.get("cadence") not in ("annual", "monthly"):
        errors.append("renewal.cadence: must be annual or monthly")
    elif r["cadence"] == "annual" and r.get("month") not in range(1, 13):
        errors.append("renewal.month: annual renewal needs a month from 1 to 12")

    elig = _section(cfg, "eligibility", errors)
    if not elig:
        errors.append("eligibility: list at least one product")
    for product, rules in elig.items():
        where = f"eligibility.{product}"
        if product not in PRODUCTS:
            errors.append(f"{where}: unknown product")
            continue
        if not isinstance(rules, dict):
            errors.append(f"{where}: must be a mapping of rules")
            continue
        errors += [f"{where}.{k}: unknown rule" for k in sorted(map(str, set(rules) - RULES))]
        emp = rules.get("employment", [])
        if not _strings(emp) or not set(emp) <= set(EMPLOYMENT):
            errors.append(f"{where}.employment: choose from {', '.join(EMPLOYMENT)}")
        for k in ("min_tenure_days", "max_pet_age"):
            if k in rules and not (isinstance(rules[k], int) and rules[k] >= 0):
                errors.append(f"{where}.{k}: must be a whole number")
        for k in ("exclude_states", "species"):
            if k in rules and not _strings(rules[k]):
                errors.append(f"{where}.{k}: must be a list")
    return errors


def parse_file(cfg: dict, text: str) -> list[dict]:
    f = cfg["file"]
    if f["format"] == "json":
        data = json.loads(text)
        for key in str(f.get("records", "")).split("."):
            if key:
                data = data[key]
        if not isinstance(data, list):
            raise ValueError("records path does not point at a list")
        return [_flatten(row) for row in data[:MAX_ROWS]]
    reader = csv.DictReader(io.StringIO(text.strip()), delimiter=f.get("delimiter", ","))
    return [row for _, row in zip(range(MAX_ROWS), reader, strict=False)]


def _flatten(row: dict, prefix: str = "") -> dict:
    out: dict = {}
    for k, v in row.items():
        if isinstance(v, dict):
            out.update(_flatten(v, f"{prefix}{k}."))
        else:
            out[prefix + k] = "" if v is None else str(v)
    return out


def next_renewal(renewal: dict, as_of: date) -> date:
    if renewal["cadence"] == "monthly":
        return (as_of.replace(day=1) + timedelta(days=32)).replace(day=1)
    this_year = date(as_of.year, renewal["month"], 1)
    return this_year if this_year > as_of else date(as_of.year + 1, renewal["month"], 1)


def eligibility(rules: dict, member: dict, as_of: date) -> list[str]:
    """Empty list means eligible; otherwise every rule that failed."""
    why = []
    if rules.get("employment") and member["employment"] not in rules["employment"]:
        why.append(f"{member['employment']} not covered")
    tenure = (as_of - member["hire_date"]).days
    if tenure < rules.get("min_tenure_days", 0):
        why.append(f"{tenure} days employed, needs {rules['min_tenure_days']}")
    if "max_pet_age" in rules and member["pet_age"] > rules["max_pet_age"]:
        why.append(f"pet is {member['pet_age']}, limit {rules['max_pet_age']}")
    if member["state"] in rules.get("exclude_states", []):
        why.append(f"not sold in {member['state']}")
    if rules.get("species") and member["pet_species"] not in rules["species"]:
        why.append(f"{member['pet_species']} not covered")
    return why


def _member(cfg: dict, row: dict) -> dict:
    fields, values = cfg["fields"], cfg.get("values", {})
    m: dict = {}
    for name, column in fields.items():
        if column not in row:
            raise ValueError(f"column '{column}' is not in the file")
        raw = (row[column] or "").strip()
        if not raw and name in REQUIRED:
            raise ValueError(f"{name} is empty")
        table = {str(k).lower(): v for k, v in values.get(name, {}).items()}
        m[name] = table.get(raw.lower(), raw)
    try:
        m["hire_date"] = datetime.strptime(m["hire_date"], cfg["file"]["date_format"]).date()
    except ValueError:
        raise ValueError(f"hire date '{m['hire_date']}' does not match {cfg['file']['date_format']}") from None
    if m["employment"] not in EMPLOYMENT:
        raise ValueError(f"employment '{m['employment']}' has no entry in values.employment")
    m["state"] = str(m["state"]).upper()
    if len(m["state"]) != 2 or not m["state"].isalpha():
        raise ValueError(f"state '{m['state']}' is not a two-letter code")
    m["pet_species"] = str(m["pet_species"]).lower()
    if not str(m["pet_age"]).isdigit():
        raise ValueError(f"pet age '{m['pet_age']}' is not a number")
    m["pet_age"] = int(m["pet_age"])
    return m


def run(config_text: str, file_text: str, as_of: date) -> dict:
    cfg, errors = load_config(config_text)
    out = {"errors": errors, "members": [], "rejects": [], "can_activate": False, "renewal_date": None}
    if errors:
        return out
    try:
        rows = parse_file(cfg, file_text)
    except (ValueError, KeyError, TypeError, AttributeError, csv.Error) as e:
        out["errors"] = [f"file could not be read as {cfg['file']['format']}: {type(e).__name__}"]
        return out
    out["renewal_date"] = next_renewal(cfg["renewal"], as_of).isoformat()
    seen: set[str] = set()
    for n, row in enumerate(rows, 1):
        try:
            m = _member(cfg, row)
            if m["member_id"] in seen:
                raise ValueError(f"duplicate member id {m['member_id']}")
        except ValueError as e:
            out["rejects"].append({"row": n, "reason": str(e)})
            continue
        seen.add(m["member_id"])
        products = {p: eligibility(r, m, as_of) for p, r in cfg["eligibility"].items()}
        group = " / ".join(m.get(level, "") for level in cfg.get("group", {}).get("levels", ["employer"]))
        out["members"].append({"id": m["member_id"], "group": group, "pet": f"{m['pet_species']}, {m['pet_age']}",
                               "products": products})
    total = len(rows)
    out["reject_rate"] = round(len(out["rejects"]) / total, 3) if total else 1.0
    out["can_activate"] = total > 0 and out["reject_rate"] <= 0.2
    return out
