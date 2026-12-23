"""Sliding-window features. The same function serves online scoring and the offline training table;
the only difference is which events have arrived."""
from collections import defaultdict

from .data import DAY

WINDOWS = {"topups_1h": 60, "topup_value_24h": DAY, "failed_debits_1h": 60}


def by_borrower(events):
    out = defaultdict(list)
    for e in events:
        out[e[0]].append(e)
    return out


def row(person, events, lag_min=0.0):
    """Features at decision time when the event stream is `lag_min` minutes behind."""
    now = person["decide_at"]
    seen = [e for e in events if e[2] <= now - lag_min]
    topups_1h = sum(1 for e in seen if e[1] == "topup" and e[2] > now - WINDOWS["topups_1h"])
    value_24h = sum(e[3] for e in seen if e[1] == "topup" and e[2] > now - WINDOWS["topup_value_24h"])
    failed_1h = sum(1 for e in seen if e[1] == "failed_debit" and e[2] > now - WINDOWS["failed_debits_1h"])
    return [topups_1h, value_24h, failed_1h, person["repaid_on_time_90d"], person["days_on_book"], person["amount"]]
