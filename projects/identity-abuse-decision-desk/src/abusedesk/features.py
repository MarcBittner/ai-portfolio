"""Two ways to compute the same features: point-in-time (what production sees) and whole-day (the offline shortcut)."""

from __future__ import annotations

NAMES = (
    "ip_events", "device_events", "prefix_sends", "prefix_completion", "failed_logins", "new_device",
    "disposable_email", "new_account", "is_agent", "agent_without_delegation", "is_sms", "is_login",
)

_STATIC = """
  failed_logins, new_device, disposable_email, (account_age < 7) AS new_account, (actor = 'agent') AS is_agent,
  (actor = 'agent' AND delegation <> 'valid') AS agent_without_delegation, (kind = 'sms') AS is_sms, (kind = 'login') AS is_login
"""

ONLINE_SQL = f"""
SELECT id,
  COUNT(*) OVER (PARTITION BY ip ORDER BY ts RANGE BETWEEN 1440 PRECEDING AND CURRENT ROW) AS ip_events,
  COUNT(*) OVER (PARTITION BY device ORDER BY ts RANGE BETWEEN 1440 PRECEDING AND CURRENT ROW) AS device_events,
  COUNT(*) OVER (PARTITION BY prefix, kind ORDER BY ts RANGE BETWEEN 60 PRECEDING AND CURRENT ROW) AS prefix_sends,
  COALESCE(AVG(completed) OVER (PARTITION BY prefix, kind ORDER BY ts RANGE BETWEEN 1440 PRECEDING AND 1 PRECEDING), 0.86)
    AS prefix_completion,
  {_STATIC}
FROM events ORDER BY id
"""

OFFLINE_SQL = f"""
SELECT id,
  COUNT(*) OVER (PARTITION BY ip, day) AS ip_events,
  COUNT(*) OVER (PARTITION BY device, day) AS device_events,
  COUNT(*) OVER (PARTITION BY prefix, kind, day) AS prefix_sends,
  AVG(completed) OVER (PARTITION BY prefix, kind, day) AS prefix_completion,
  {_STATIC}
FROM events ORDER BY id
"""
