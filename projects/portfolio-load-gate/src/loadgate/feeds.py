"""One contract per feed. A new feed is a new entry here, not new loading code."""

FEEDS = {
    "sites": {
        "columns": {"site_id": str, "site_name": str, "state": str, "kw_dc": float, "battery_kwh": float, "in_service": "date"},
        "key": ["site_id"],
        "total": None,
        "renames": {},
    },
    "contracts": {
        "columns": {"contract_id": str, "site_id": str, "customer_name": str, "rate_usd_kwh": float, "start_date": "date"},
        "key": ["contract_id"],
        "total": None,
        "renames": {"price_per_kwh": "rate_usd_kwh"},
    },
    "meter": {
        "columns": {"site_id": str, "month": "month", "kwh": float},
        "key": ["site_id", "month"],
        "total": "kwh",
        "renames": {},
    },
    "invoices": {
        "columns": {"invoice_id": str, "contract_id": str, "month": "month", "kwh_billed": float, "amount_usd": float},
        "key": ["invoice_id"],
        "total": "amount_usd",
        "renames": {},
    },
}
