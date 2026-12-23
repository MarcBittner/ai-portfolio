"""The old warehouse's report rules, the new load, and the changes waiting to be merged into it."""

LEGACY_SQL = """
SELECT l.line_id, l.plant,
       substr(local_date(l.shipped_utc, p.tz), 1, 7) AS month,
       CASE WHEN l.unit = 'box' THEN l.qty * i.units_per_box ELSE l.qty END AS pieces,
       l.unit_price,
       local_date(l.shipped_utc, p.tz) <= l.confirmed_ship AS on_time
FROM so_lines l
JOIN plants p USING (plant)
JOIN items i USING (item_id)
JOIN customers c USING (customer_id)
WHERE l.status <> 'Canceled' AND c.intercompany = 0
"""

_SHIP_DATE = {"utc": "substr(l.shipped_utc, 1, 10)",
              "minus5": "date(l.shipped_utc, '-5 hours')",
              "local": "local_date(l.shipped_utc, p.tz)"}


def new_sql(merged: set[str]) -> str:
    ship = _SHIP_DATE["local" if "tz" in merged else "minus5" if "minus5" in merged else "utc"]
    pieces = ("CASE WHEN l.unit = 'box' THEN l.qty * i.units_per_box ELSE l.qty END"
              if "uom" in merged else "l.qty")
    promise = "confirmed_ship" if "promise" in merged else "requested_ship"
    where = []
    if "canceled" in merged:
        where.append("l.status <> 'Canceled'")
    if "interco" in merged:
        where.append("c.intercompany = 0")
    return f"""
SELECT l.line_id, l.plant,
       substr({ship}, 1, 7) AS month,
       {pieces} AS pieces,
       l.unit_price,
       {ship} <= l.{promise} AS on_time
FROM so_lines l
JOIN plants p USING (plant)
JOIN items i USING (item_id)
JOIN customers c USING (customer_id)
WHERE {" AND ".join(where) or "1 = 1"}
"""


# key -> (report it mostly affects, title, author, the author's note, SQL shown in the review)
CHANGES = {
    "uom": ("Units shipped", "Convert boxes to pieces", "Priya",
            "The ERP sends some lines in boxes. The old report counted pieces.",
            "CASE WHEN l.unit = 'box' THEN l.qty * i.units_per_box ELSE l.qty END AS pieces"),
    "canceled": ("Net shipped revenue", "Leave out canceled lines", "Priya",
                 "Canceled lines still arrive from the ERP with a quantity.",
                 "WHERE l.status <> 'Canceled'"),
    "interco": ("Net shipped revenue", "Leave out sales to our own companies", "Dan",
                "Finance does not report intercompany shipments as revenue.",
                "WHERE c.intercompany = 0"),
    "minus5": ("Net shipped revenue", "Shift ship times back 5 hours", "Dan",
               "Month-end shipments land in the wrong month. Five hours fixed the ones I checked.",
               "date(l.shipped_utc, '-5 hours') AS ship_date"),
    "tz": ("Net shipped revenue", "Use each plant's own time zone", "Dan",
           "Second try after review: convert with the plant's time zone, not a fixed number of hours.",
           "local_date(l.shipped_utc, p.tz) AS ship_date"),
    "promise": ("On-time delivery", "Measure on-time against the confirmed date", "Priya",
                "The old procedure used the confirmed date. The new load picked up the requested date.",
                "ship_date <= l.confirmed_ship AS on_time"),
}
