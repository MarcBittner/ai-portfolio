"""Row checks shared by the delta-rs pipeline and the PySpark job."""

KEYS = {
    "erp": ["order_no", "item_code"],
    "wms": ["shipment_id", "wms_code"],
    "pos": ["store_code", "upc", "week"],
    "stores": ["store_code", "effective_from"],
    "crosswalk": ["source", "code"],
}
COUNT_FIELD = {"erp": "cases", "wms": "cases", "pos": "units"}


def reject_reason(feed, row):
    for key in KEYS[feed]:
        if not row.get(key):
            return f"missing {key}"
    field = COUNT_FIELD.get(feed)
    if field and (type(row.get(field)) is not int or row[field] <= 0):
        return f"{field} is not a positive whole number: {row.get(field)!r}"
    return None


def split(feed, rows):
    """Return (latest good row per key, rejected rows with reasons)."""
    good, bad = {}, []
    for row in rows:
        reason = reject_reason(feed, row)
        if reason:
            bad.append((row, reason))
            continue
        key = tuple(row[k] for k in KEYS[feed])
        if key not in good or row["updated_at"] > good[key]["updated_at"]:
            good[key] = row
    return list(good.values()), bad
