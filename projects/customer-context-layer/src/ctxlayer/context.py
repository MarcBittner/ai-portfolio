"""What leaves the warehouse for an agent or a marketing tool."""
from .semantic import LAYER


def mask(value: str | None, kind: str) -> str | None:
    if not value:
        return None
    if kind == "email":
        name, _, domain = value.partition("@")
        return f"{name[:1]}***@{domain}"
    return f"***{value[-2:]}"


def context_pack(person: dict) -> dict:
    """The agent's view: no contact details, evidence for every merge, and what it may do."""
    allowed = person["email_consent"]
    return {
        "person_id": person["person_id"],
        "name": person["display_name"],
        "contact": {"email": mask(person["email"], "email"), "phone": mask(person["phone"], "phone")},
        "facts": {"lifetime_value": person["lifetime_value"], "orders": person["orders"],
                  "last_order_on": str(person["last_order_on"]) if person["last_order_on"] else None,
                  "open_cart_item": person["open_cart_item"]},
        "policy": {"may_email": allowed, "why": "latest consent record says yes" if allowed
                   else "no consent on the latest record, so do not contact"},
        "joined_from": [r["record_id"] for r in person["records"]],
        "evidence": [f"{e['record_a']} = {e['record_b']}: {e['reason']}" for e in person["links"]],
    }


def activation(warehouse, segments: list[str]) -> dict:
    """Reverse-ETL dry run: the rows a CRM sync would receive. Nothing is sent."""
    if not segments or any(s not in LAYER["segments"] for s in segments):
        raise KeyError("unknown segment")
    where = " and ".join(f"({LAYER['segments'][s]['sql']})" for s in segments)
    people = warehouse.rows(f"select * from gold.customer_360 where {where} order by lifetime_value desc, person_id")
    rows, no_consent, no_crm = [], 0, 0
    for p in people:
        if not p["email_consent"]:
            no_consent += 1
        elif not p["crm_id"]:
            no_crm += 1
        else:
            rows.append({"external_id": p["crm_id"], "audience": "+".join(segments),
                         "lifetime_value": p["lifetime_value"], "cart_item": p["open_cart_item"]})
    return {"matched": len(people), "to_sync": len(rows), "held_no_consent": no_consent, "held_no_crm_id": no_crm,
            "rows": rows[:8], "sent": 0}
