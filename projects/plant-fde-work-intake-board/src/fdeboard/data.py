"""Fictional sites, engineers, priorities and intake notes. Nothing here is real."""

from __future__ import annotations

SITES = {
    "ridgeline": "Ridgeline machining plant (CNC, 3 shifts)",
    "harbor": "Harbor assembly plant (battery packs)",
    "lakeside": "Lakeside fabrication plant (weld, paint)",
}

STRATEGIC = {
    "downtime": 1.0,
    "quality": 0.9,
    "changeover": 0.7,
    "traceability": 0.8,
    "manual_entry": 0.5,
    "material": 0.6,
}

ENGINEERS = [
    {"name": "FDE-1", "site": "ridgeline", "skills": ["downtime", "changeover", "manual_entry"], "weeks_free": 5},
    {"name": "FDE-2", "site": "harbor", "skills": ["quality", "traceability", "manual_entry"], "weeks_free": 4},
    {"name": "FDE-3", "site": "lakeside", "skills": ["material", "downtime", "quality"], "weeks_free": 3},
]

INTAKE = [
    {"id": "R-101", "site": "ridgeline", "text": "Press 4 stops about 6 hours a week waiting on maintenance because the work order is on paper and nobody sees the alarm in the MES."},
    {"id": "R-102", "site": "harbor", "text": "Operators retype cell test results from the tester into a spreadsheet, roughly 12 hours a week, and we ship with typos."},
    {"id": "R-103", "site": "lakeside", "text": "Paint line changeover takes 90 minutes per color change, 10 changes a week. Setup sheets are in a binder."},
    {"id": "R-104", "site": "harbor", "text": "When a pack fails final test we cannot trace which module lot went into it. Quality spends 8 hours a week on lookups in the ERP."},
    {"id": "R-105", "site": "ridgeline", "text": "We scrap about 40 brackets a month because the offset is wrong after tool changes. The CNC controller exports a log but nobody reads it."},
    {"id": "R-106", "site": "lakeside", "text": "Weld wire stock runs out unexpectedly, 3 hours of line stoppage a week. Inventory is counted by hand in a spreadsheet."},
    {"id": "R-107", "site": "lakeside", "text": "Replace the whole plant scheduling system from scratch across every line."},
    {"id": "R-108", "site": "ridgeline", "text": "Cafeteria menu board is hard to read."},
]

SHIPPED = [
    {"id": "S-01", "title": "Press alarm to work-order push", "metric": "downtime hours/week", "baseline": 6.0, "predicted": 3.0, "after": [3.4, 3.1, 2.9, 3.3, 3.0, 3.2], "weeks": 6, "lower_is_better": True},
    {"id": "S-02", "title": "Tester-to-record auto capture", "metric": "retype hours/week", "baseline": 12.0, "predicted": 1.0, "after": [7.5, 8.0, 7.0], "weeks": 3, "lower_is_better": True},
    {"id": "S-03", "title": "Offset check after tool change", "metric": "scrap parts/month", "baseline": 40.0, "predicted": 10.0, "after": [31.0, 28.0, 33.0, 30.0, 29.0, 32.0, 30.0, 31.0], "weeks": 8, "lower_is_better": True},
]
