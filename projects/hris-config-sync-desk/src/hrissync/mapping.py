"""Canonical employee model, the transform vocabulary and config-driven record mapping."""

import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

ENUMS = {
    "employment_type": {"FULL_TIME", "PART_TIME", "CONTRACTOR", "INTERN"},
    "status": {"ACTIVE", "ON_LEAVE", "TERMINATED"},
    "pay_frequency": {"WEEKLY", "BIWEEKLY", "SEMIMONTHLY", "MONTHLY"},
}
FIELDS = {
    "employee_id": "id",
    "first_name": "text",
    "last_name": "text",
    "email": "email",
    "department": "text",
    "title": "text",
    "manager_id": "id",
    "employment_type": "enum",
    "start_date": "date",
    "status": "enum",
    "annual_salary_cents": "cents",
    "pay_frequency": "enum",
}
REQUIRED_TO_CREATE = ("employee_id", "first_name", "last_name", "email", "start_date")
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")
_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,39}$")


class MapError(ValueError):
    pass


_MISSING = object()


def get_path(rec, path: str):
    cur = rec
    for part in path.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return _MISSING
        cur = cur[part]
    return cur


def flatten(rec, prefix: str = "") -> dict:
    out = {}
    for k, v in rec.items():
        p = f"{prefix}.{k}" if prefix else k
        if isinstance(v, dict):
            out.update(flatten(v, p))
        else:
            out[p] = v
    return out


def valid_transform(t: str) -> bool:
    return t in {"copy", "trim", "lower", "upper", "dollars_to_cents", "enum", "name_first", "name_last"} or (
        t.startswith("date:") and "%" in t
    )


def _split_name(v: str) -> tuple[str, str]:
    v = v.strip()
    if "," in v:
        last, first = (s.strip() for s in v.split(",", 1))
        return first, last
    parts = v.split()
    if len(parts) < 2:
        raise MapError(f"cannot split {v!r}: name_first/name_last need a full name; a field holding one name needs trim")
    return " ".join(parts[:-1]), parts[-1]


def transform(t: str, value, target: str, enums: dict | None = None):
    if value is None:
        raise MapError("value is null")
    if t == "copy":
        return value
    s = str(value)
    if t == "trim":
        return s.strip()
    if t == "lower":
        return s.strip().lower()
    if t == "upper":
        return s.strip().upper()
    if t.startswith("date:"):
        try:
            return datetime.strptime(s.strip(), t[5:]).date().isoformat()
        except ValueError as e:
            raise MapError(f"{s!r} is not a date in format {t[5:]}") from e
    if t == "dollars_to_cents":
        try:
            d = Decimal(s.replace(",", "").replace("$", "").strip())
        except InvalidOperation as e:
            raise MapError(f"{s!r} is not an amount") from e
        cents = d * 100
        if cents != cents.to_integral_value():
            raise MapError(f"{s!r} has fractions of a cent")
        return int(cents)
    if t == "enum":
        override = (enums or {}).get(target, {})
        key = s.strip().lower()
        if key in override:
            return override[key]
        norm = re.sub(r"[\s-]+", "_", s.strip()).upper()
        if norm in ENUMS.get(target, set()):
            return norm
        raise MapError(f"{s!r} is not a known {target} value")
    if t in ("name_first", "name_last"):
        first, last = _split_name(s)
        return first if t == "name_first" else last
    raise MapError(f"unknown transform {t!r}")


def check_value(target: str, v) -> str | None:
    kind = FIELDS[target]
    if kind == "email" and not (isinstance(v, str) and _EMAIL.match(v)):
        return f"{v!r} is not an email address"
    if kind == "id" and not (isinstance(v, str) and _ID.match(v)):
        return f"{v!r} is not an id"
    if kind == "text" and not (isinstance(v, str) and v.strip()):
        return "empty text"
    if kind == "date":
        try:
            d = date.fromisoformat(str(v))
        except ValueError:
            return f"{v!r} is not an ISO date"
        if not date(1950, 1, 1) <= d <= date(2030, 12, 31):
            return f"{v} is outside 1950-2030"
    if kind == "cents" and not (isinstance(v, int) and 0 < v <= 2_000_000_00):
        return f"{v!r} is outside $0-$2,000,000 a year"
    if kind == "enum" and v not in ENUMS[target]:
        return f"{v!r} is not one of {sorted(ENUMS[target])}"
    return None


def sources(spec) -> list[str]:
    s = spec.get("source")
    return list(s) if isinstance(s, list) else [s]


def map_record(cfg: dict, rec: dict) -> tuple[dict, list[dict], list[str]]:
    """Returns (mapped values, per-field steps, errors). Errors mean the record is held."""
    out, steps, errors = {}, [], []
    for spec in cfg["fields"]:
        target, t = spec["target"], spec.get("transform", "copy")
        src, raw = None, _MISSING
        for path in sources(spec):
            raw = get_path(rec, path)
            if raw is not _MISSING:
                src = path
                break
        if raw is _MISSING:
            if spec.get("required") or target in REQUIRED_TO_CREATE:
                errors.append(f"{target}: source field {' or '.join(sources(spec))} is missing")
            steps.append({"target": target, "source": "/".join(sources(spec)), "ok": False, "detail": "missing"})
            continue
        try:
            v = transform(t, raw, target, cfg.get("enums"))
            problem = check_value(target, v)
        except MapError as e:
            v, problem = None, str(e)
        if problem:
            errors.append(f"{target}: {problem}")
        else:
            out[target] = v
        steps.append(
            {
                "target": target,
                "source": src,
                "raw": raw,
                "transform": t,
                "value": v,
                "ok": not problem,
                "detail": problem or "",
            }
        )
    return out, steps, errors


def unmapped_paths(cfg: dict, rec: dict) -> list[str]:
    used = {p for spec in cfg["fields"] for p in sources(spec)}
    return [p for p in flatten(rec) if p not in used and not any(u.startswith(p + ".") for u in used)]
