from datetime import datetime

import numpy as np

from pagergate.data import Dataset, Incident, Series

START = datetime(2026, 7, 6)  # a Monday, 00:00


def flat(minutes, value, **changes):
    """A flat line with changes such as m10_20=5 (minutes 10 to 19 are 5)."""
    a = np.full(minutes, float(value))
    for key, v in changes.items():
        lo, hi = key[1:].split("_")
        a[int(lo):int(hi)] = v
    return a


def dataset(series, incidents=()):
    rows = [Series(m, tags, values, kind) for m, tags, values, kind in series]
    return Dataset(START, len(rows[0].values), rows, list(incidents))


def incident(start, end, service="api", reported=None, id="INC-1", by="community"):
    return Incident(id, service, start, end, by, end if reported is None else reported, "what happened")


def monitor_tf(query, critical, message="Look at https://runbooks.example.com/api @pagerduty-sre", extra="", name="m"):
    return f'''
resource "datadog_monitor" "{name}" {{
  name    = "{name}"
  type    = "query alert"
  message = "{message}"
  query   = "{query}"
  monitor_thresholds {{
    critical = {critical}
  }}
  {extra}
  tags = ["service:api"]
}}
'''
