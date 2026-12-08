"""JSON Schemas for the three document kinds, plus business rules that run after them."""

from datetime import date

from jsonschema import Draft202012Validator

KINDS = ("invoice", "ticket", "job")
_DATE = {"type": "string", "pattern": r"^\d{4}-\d{2}-\d{2}$"}
_CUR = {"enum": ["USD", "EUR", "GBP"]}

SCHEMAS: dict[str, dict] = {
    "invoice": {
        "type": "object",
        "additionalProperties": False,
        "required": ["invoice_number", "vendor", "invoice_date", "due_date", "currency",
                     "line_items", "total"],
        "properties": {
            "invoice_number": {"type": "string", "pattern": r"^INV-\d{4}-\d{4}$"},
            "vendor": {"type": "string", "minLength": 1},
            "invoice_date": _DATE,
            "due_date": _DATE,
            "currency": _CUR,
            "line_items": {
                "type": "array", "minItems": 1,
                "items": {
                    "type": "object", "additionalProperties": False,
                    "required": ["description", "quantity", "unit_price"],
                    "properties": {
                        "description": {"type": "string", "minLength": 1},
                        "quantity": {"type": "integer", "minimum": 1},
                        "unit_price": {"type": "number", "minimum": 0},
                    },
                },
            },
            "total": {"type": "number", "minimum": 0},
        },
    },
    "ticket": {
        "type": "object",
        "additionalProperties": False,
        "required": ["ticket_id", "customer_email", "subject", "priority", "category",
                     "product"],
        "properties": {
            "ticket_id": {"type": "string", "pattern": r"^TCK-\d{5}$"},
            "customer_email": {"type": "string", "pattern": r"^[^@\s<>]+@[^@\s<>]+\.\w+$"},
            "subject": {"type": "string", "minLength": 1},
            "priority": {"enum": ["low", "medium", "high", "urgent"]},
            "category": {"enum": ["billing", "bug", "access", "feature"]},
            "product": {"type": "string", "minLength": 1},
        },
    },
    "job": {
        "type": "object",
        "additionalProperties": False,
        "required": ["job_id", "title", "company", "location", "remote", "employment_type",
                     "salary_min", "salary_max", "currency", "skills"],
        "properties": {
            "job_id": {"type": "string", "pattern": r"^JOB-\d{4}$"},
            "title": {"type": "string", "minLength": 1},
            "company": {"type": "string", "minLength": 1},
            "location": {"type": "string", "minLength": 1},
            "remote": {"type": "boolean"},
            "employment_type": {"enum": ["full_time", "part_time", "contract"]},
            "salary_min": {"type": "integer", "minimum": 0},
            "salary_max": {"type": "integer", "minimum": 0},
            "currency": _CUR,
            "skills": {"type": "array", "minItems": 1, "items": {"type": "string",
                                                                  "minLength": 1}},
        },
    },
}

_VALIDATORS = {k: Draft202012Validator(v) for k, v in SCHEMAS.items()}


def _path(parts) -> str:
    return ".".join(str(p) for p in parts)


def _schema_errors(kind: str, obj) -> list[dict]:
    out = []
    for e in sorted(_VALIDATORS[kind].iter_errors(obj), key=lambda e: list(e.absolute_path)):
        parts = list(e.absolute_path)
        if e.validator == "required":
            missing = [m for m in e.validator_value if m not in e.instance]
            for name in missing:
                out.append({"path": _path([*parts, name]), "keyword": "required",
                            "message": f"missing required property '{name}'"})
            continue
        if e.validator == "additionalProperties":
            extra = sorted(set(e.instance) - set(e.schema.get("properties", {})))
            for name in extra:
                out.append({"path": _path([*parts, name]), "keyword": "additionalProperties",
                            "message": f"unexpected property '{name}'"})
            continue
        out.append({"path": _path(parts), "keyword": e.validator,
                    "message": e.message[:160]})
    return out


def _rule_errors(kind: str, obj: dict) -> list[dict]:
    errs = []
    if kind == "invoice":
        calc = round(sum(i["quantity"] * i["unit_price"] for i in obj["line_items"]), 2)
        if abs(calc - obj["total"]) > 0.01:
            errs.append({"path": "total", "keyword": "rule",
                         "message": f"total {obj['total']} != sum of line items {calc}"})
        if date.fromisoformat(obj["due_date"]) < date.fromisoformat(obj["invoice_date"]):
            for p in ("invoice_date", "due_date"):
                errs.append({"path": p, "keyword": "rule",
                             "message": "due_date is before invoice_date"})
    elif kind == "job" and obj["salary_min"] > obj["salary_max"]:
        for p in ("salary_min", "salary_max"):
            errs.append({"path": p, "keyword": "rule",
                         "message": "salary_min is greater than salary_max"})
    return errs


def validate(kind: str, obj) -> list[dict]:
    """Schema errors first; business rules run only once the schema passes."""
    errs = _schema_errors(kind, obj)
    if errs:
        return errs
    try:
        return _rule_errors(kind, obj)
    except (ValueError, TypeError, KeyError):
        return [{"path": "", "keyword": "rule", "message": "values not comparable"}]
