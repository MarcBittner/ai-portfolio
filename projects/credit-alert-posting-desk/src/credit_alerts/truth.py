"""Expected outcomes written by hand from the feed. The core modules never import this."""

DISPOSITIONS = [
    ("a-1001", "posted"), ("b-2001", "merged"), ("a-1002", "posted"), ("a-1001", "redelivery"),
    ("c-3001", "posted"), ("b-2002", "posted"), ("c-3002", "merged"), ("a-1003", "suppressed"),
    ("b-2003", "posted"), ("c-3003", "held"), ("a-1004", "posted"), ("b-2002", "redelivery"),
    ("c-3004", "merged"), ("a-1005", "posted"), ("b-2004", "held"), ("c-3005", "held"),
    ("a-1006", "posted"), ("b-2005", "merged"), ("c-3006", "merged"), ("a-1004", "redelivery"),
]
ALERTS = 8
NORTHWIND_SOURCES = 3
NAIVE_CRASH_ALERTS = 9
NAIVE_FAILED = {"one_alert_per_fact", "one_notice_per_fact"}

BAD_NOTICES = [
    ("Hi Avery, this inquiry from Northwind Bank is confirmed fraud.", "claims"),
    ("Hi Avery, Northwind Bank checked your credit on December 9, 2026.", "numbers"),
    ("Hi Avery, Northwind Bank checked your credit; Jordan saw the same.", "another consumer"),
    ("Hi Avery, Northwind Bank checked your credit. We have frozen your file.", "claims"),
]
GOOD_NOTICE = ("Hi Avery, Northwind Bank made a credit inquiry reported December 8, 2026. "
               "If you do not recognise it, open the app to review it.")
