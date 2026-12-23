"""A connector is data: a table of source paths. A customer's custom fields are an override of that table."""

from pydantic import ValidationError

from .canonical import Order

SOURCES = {
    "p2p": {
        "label": "Procure-to-pay system",
        "fields": {
            "external_id": "po.number", "version": "po.revision", "supplier_ref": "po.supplier.id",
            "supplier_name": "po.supplier.name", "tax_id": "po.supplier.tax_id", "currency": "po.currency",
            "terms_days": "po.payment_terms_days", "lines": "po.items",
        },
        "line_fields": {"line_no": "no", "description": "text", "amount": "total", "contract_ref": "agreement"},
    },
    "erp": {
        "label": "ERP purchasing module",
        "fields": {
            "external_id": "EBELN", "version": "REVNO", "supplier_ref": "LIFNR", "supplier_name": "NAME1",
            "tax_id": "STCEG", "currency": "WAERS", "terms_days": "ZBD1T", "lines": "ITEMS",
        },
        "line_fields": {"line_no": "EBELP", "description": "TXZ01", "amount": "NETWR", "contract_ref": "KONNR"},
    },
}


class MappingError(ValueError):
    pass


def lookup(payload: object, path: str) -> object:
    for part in path.split("."):
        if not isinstance(payload, dict) or part not in payload:
            raise MappingError(f"field '{path}' is missing from the message")
        payload = payload[part]
    return payload


def translate(source: str, payload: dict, overrides: dict | None = None) -> Order:
    if source not in SOURCES:
        raise MappingError(f"no connector for '{source}'")
    spec, custom = SOURCES[source], (overrides or {}).get(source, {})
    fields = {**spec["fields"], **custom.get("fields", {})}
    line_fields = {**spec["line_fields"], **custom.get("line_fields", {})}
    values = {name: lookup(payload, path) for name, path in fields.items()}
    if not isinstance(values["lines"], list):
        raise MappingError("the order has no list of lines")
    values["lines"] = [{name: lookup(item, path) for name, path in line_fields.items()} for item in values["lines"]]
    try:
        return Order.model_validate(values)
    except ValidationError as exc:
        first = exc.errors()[0]
        raise MappingError(f"{'.'.join(str(p) for p in first['loc'])}: {first['msg']}") from exc
