"""Hand-labelled expectations, worked out on a calendar. The audit code never imports this."""

# line: (verdict, rules that must fire, allowed amount)
SAMPLE = {
    "L1": ("ok", set(), 800),
    "L2": ("dispute", {"FREE_TIME"}, 800),
    "L3": ("dispute", {"HOLD"}, 800),
    "L4": ("dispute", {"AFTER_END"}, 800),
    "L5": ("dispute", {"CLOSED"}, 1200),
    "L6": ("dispute", {"NO_APPOINTMENT"}, 600),
    "L7": ("dispute", {"RATE"}, 600),
    "L8": ("dispute", {"DUPLICATE"}, 0),
    "L9": ("review", {"FEED_CONFLICT"}, 1200),
    "L10": ("dispute", {"LATE_INVOICE"}, 0),
    "L11": ("ok", set(), 450),
}
SAMPLE_TOTALS = {"billed": 10890, "dispute": 3640, "review": 400}
# L6 loses two charged days; L7 free time is pushed two days later. $300 each.
AFTER_CONGESTION_NOTICE = 4240

# name, line, terminal rows, invoice date, (verdict, rules, allowed)
EDGE = [
    ("invoiced on day 30 is in time", ("E1", "ZZZU2000001", "detention", "2026-11-07", "2026-11-08", 150),
     [("ZZZU2000001", "OGF", "2026-11-02T08:00"), ("ZZZU2000001", "IGE", "2026-11-08T08:00")],
     "2026-12-08", ("ok", set(), 300)),
    ("invoiced on day 31 is late", ("E2", "ZZZU2000002", "detention", "2026-11-07", "2026-11-08", 150),
     [("ZZZU2000002", "OGF", "2026-11-02T08:00"), ("ZZZU2000002", "IGE", "2026-11-08T08:00")],
     "2026-12-09", ("dispute", {"LATE_INVOICE"}, 0)),
    ("holiday and weekend do not use up demurrage free time",
     ("E3", "ZZZU2000003", "demurrage", "2026-12-01", "2026-12-02", 200),
     [("ZZZU2000003", "AVL", "2026-11-24T08:00"), ("ZZZU2000003", "OGF", "2026-12-02T08:00")],
     "2026-12-09", ("dispute", {"FREE_TIME"}, 200)),
    ("no gate-out event goes to a person", ("E4", "ZZZU2000004", "demurrage", "2026-11-07", "2026-11-10", 200),
     [("ZZZU2000004", "AVL", "2026-11-02T08:00")], "2026-11-30", ("review", {"MISSING_EVENT"}, 800)),
    ("rate under tariff is accepted", ("E5", "ZZZU2000005", "detention", "2026-11-07", "2026-11-09", 120),
     [("ZZZU2000005", "OGF", "2026-11-02T08:00"), ("ZZZU2000005", "IGE", "2026-11-09T08:00")],
     "2026-11-30", ("ok", set(), 360)),
]

NOTICES = [
    ("No empty return appointments were available on November 11 and November 12, 2026.",
     ("2026-11-11", "2026-11-12")),
    ("Empty return slots were unavailable November 3 through 5.", ("2026-11-03", "2026-11-05")),
    ("Some customers may see delays next week.", None),
    ("The office will be closed on December 24 for a staff event.", None),
]
