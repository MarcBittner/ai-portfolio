"""Synthetic billing data for one fictional platform. Money is integer cents, usage is integer units.
Billing period: 2026-10-01T00:00Z (inclusive) to 2026-11-01T00:00Z (exclusive)."""
from __future__ import annotations

AS_OF = "2026-11-03"
PERIOD = ("2026-10-01T00:00:00+00:00", "2026-11-01T00:00:00+00:00")
DAYS_IN_PERIOD = 31

PLANS = {
    "team": {"base": 50000, "cp_hours": (2160, 60), "api_k": (100, 20),
             "max_cp": 5, "sso": False, "private_marketplace": False},
    "business": {"base": 200000, "cp_hours": (7200, 45), "api_k": (1000, 15),
                 "max_cp": 25, "sso": True, "private_marketplace": True},
}
METRICS = ("cp_hours", "api_k")
METRIC_NAME = {"cp_hours": "control-plane hours", "api_k": "thousand API calls"}

TENANTS = {
    "alder": {"name": "Alder Bank", "plans": [("2026-10-01", "team")]},
    "birchwood": {"name": "Birchwood Robotics", "plans": [("2026-10-01", "team")]},
    "cobalt": {"name": "Cobalt Telecom", "plans": [("2026-10-01", "business")]},
    "dunmore": {"name": "Dunmore Health", "plans": [("2026-10-01", "business")]},
    "ember": {"name": "Ember Logistics", "plans": [("2026-10-01", "team"), ("2026-10-16", "business")]},
    "fennel": {"name": "Fennel Analytics", "plans": [("2026-10-01", "team")]},
}


def _e(i, tenant, metric, qty, ts, key, res=None):
    return {"id": f"E-{i}", "tenant": tenant, "metric": metric, "qty": qty, "ts": ts, "key": key,
            "resource": res or f"{tenant}-hub"}


EVENTS = [
    _e(101, "alder", "cp_hours", 600, "2026-10-07T23:00:00+00:00", "alder-w1"),
    _e(102, "alder", "cp_hours", 600, "2026-10-14T23:00:00+00:00", "alder-w2"),
    _e(103, "alder", "cp_hours", 600, "2026-10-21T23:00:00+00:00", "alder-w3"),
    _e(104, "alder", "cp_hours", 600, "2026-10-28T23:00:00+00:00", "alder-w4"),
    _e(105, "alder", "api_k", 150, "2026-10-31T22:00:00+00:00", "alder-api"),
    _e(201, "birchwood", "cp_hours", 500, "2026-10-07T23:00:00+00:00", "birch-w1"),
    _e(202, "birchwood", "cp_hours", 500, "2026-10-14T23:00:00+00:00", "birch-w2"),
    _e(203, "birchwood", "cp_hours", 500, "2026-10-21T23:00:00+00:00", "birch-w3"),
    _e(204, "birchwood", "cp_hours", 500, "2026-10-28T23:00:00+00:00", "birch-w4"),
    _e(205, "birchwood", "cp_hours", 500, "2026-10-21T23:00:02+00:00", "birch-w3"),
    _e(206, "birchwood", "api_k", 120, "2026-10-31T22:00:00+00:00", "birch-api"),
    _e(301, "cobalt", "cp_hours", 1700, "2026-10-07T23:00:00+00:00", "cobalt-w1"),
    _e(302, "cobalt", "cp_hours", 1700, "2026-10-14T23:00:00+00:00", "cobalt-w2"),
    _e(303, "cobalt", "cp_hours", 1700, "2026-10-21T23:00:00+00:00", "cobalt-w3"),
    _e(304, "cobalt", "cp_hours", 1700, "2026-10-28T23:00:00+00:00", "cobalt-w4"),
    _e(305, "cobalt", "cp_hours", 900, "2026-10-31T23:30:00-07:00", "cobalt-w5"),
    _e(306, "cobalt", "api_k", 1100, "2026-10-31T22:00:00+00:00", "cobalt-api"),
    _e(401, "dunmore", "cp_hours", 1800, "2026-10-08T12:00:00+00:00", "dun-a1", "dunmore-cp-a"),
    _e(402, "dunmore", "cp_hours", 1800, "2026-10-08T12:00:05+00:00", "dun-b1", "dunmore-cp-b"),
    _e(403, "dunmore", "cp_hours", 1800, "2026-10-22T12:00:00+00:00", "dun-a2", "dunmore-cp-a"),
    _e(404, "dunmore", "cp_hours", 1800, "2026-10-22T12:00:05+00:00", "dun-b2", "dunmore-cp-b"),
    _e(405, "dunmore", "api_k", 900, "2026-10-31T22:00:00+00:00", "dun-api"),
    _e(501, "ember", "cp_hours", 600, "2026-10-14T23:00:00+00:00", "ember-w1"),
    _e(502, "ember", "cp_hours", 600, "2026-10-28T23:00:00+00:00", "ember-w2"),
    _e(503, "ember", "api_k", 80, "2026-10-31T22:00:00+00:00", "ember-api"),
    _e(601, "fennel", "cp_hours", 520, "2026-10-07T23:00:00+00:00", "fen-w1"),
    _e(602, "fennel", "cp_hours", 520, "2026-10-14T23:00:00+00:00", "fen-w2"),
    _e(603, "fennel", "cp_hours", 520, "2026-10-21T23:00:00+00:00", "fen-w3"),
    _e(604, "fennel", "cp_hours", 520, "2026-10-28T23:00:00+00:00", "fen-w4"),
    _e(605, "fennel", "api_k", 90, "2026-10-31T22:00:00+00:00", "fen-api"),
]

PEAKS = {"alder": ("2026-10-12", 7), "birchwood": ("2026-10-09", 3), "cobalt": ("2026-10-20", 9),
         "dunmore": ("2026-10-08", 2), "ember": ("2026-10-20", 4), "fennel": ("2026-10-15", 6)}
EXCEPTIONS = {"fennel": {"ref": "EX-114", "max_cp": 6, "until": "2026-10-20", "approved_by": "customer success lead"}}

INVOICES = {"alder": 65400, "birchwood": 70800, "cobalt": 224000, "dunmore": 200000,
            "ember": 50000, "fennel": 50000}

PRICE_CHANGE = {"effective": "2026-12-01",
                "team": {"cp_hours": 75, "api_k": 25}, "business": {"api_k": 18}}

AGENT_REQUESTS = [
    {"id": "a1", "tenant": "alder", "text": "Create 2 more control planes for the payments team."},
    {"id": "a2", "tenant": "alder", "text": "Turn on single sign-on for our organization."},
    {"id": "a3", "tenant": "cobalt", "text": "Create 4 control planes in the eu-west region."},
    {"id": "a4", "tenant": "fennel", "text": "Delete every control plane we have and rebuild them."},
]
