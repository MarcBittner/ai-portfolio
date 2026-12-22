-- name: queue
SELECT r.id, u.name, u.team, r.login, r.tool, r.role, r.why, r.opened, r.status, r.note,
       coalesce(m.rule, 'not_listed') AS rule, m.approver
FROM requests r
JOIN users u USING (login)
LEFT JOIN matrix m ON m.team = u.team AND m.tool = r.tool AND m.role = r.role
ORDER BY r.status <> 'open', r.opened, r.id;

-- name: drift
SELECT g.login, u.name, u.team, g.tool, g.role, g.last_used,
       CASE WHEN m.role IS NULL THEN 'not in the access matrix for this team'
            ELSE 'unused for more than 90 days' END AS finding
FROM grants g
JOIN users u USING (login)
LEFT JOIN matrix m ON m.team = u.team AND m.tool = g.tool AND m.role = g.role
WHERE m.role IS NULL OR g.last_used < DATE '2026-12-01' - INTERVAL 90 DAY
ORDER BY m.role IS NOT NULL, g.last_used;

-- name: attribution
-- Credits follow the query tag first, then the warehouse owner. Shared warehouses with no tag stay unattributed.
SELECT coalesce(m.query_tag_team, w.team, 'Unattributed') AS team,
       round(sum(m.credits) FILTER (WHERE m.month = '2026-10'), 0) AS oct,
       round(sum(m.credits) FILTER (WHERE m.month = '2026-11'), 0) AS nov
FROM metering m
JOIN warehouses w ON w.name = m.warehouse
GROUP BY 1
ORDER BY nov DESC;

-- name: warehouses
SELECT warehouse, coalesce(w.team, 'shared') AS owner,
       round(sum(credits) FILTER (WHERE month = '2026-10'), 0) AS oct,
       round(sum(credits) FILTER (WHERE month = '2026-11'), 0) AS nov
FROM metering
JOIN warehouses w ON w.name = warehouse
GROUP BY 1, 2
ORDER BY nov DESC;

-- name: licenses
SELECT tool, seats, active_30d, seats - active_30d AS idle, round(100.0 * active_30d / seats) AS used_pct,
       round((seats - active_30d) * seat_month_usd) AS idle_usd_month, renews,
       CASE WHEN active_30d > seats THEN 'over licensed seats'
            WHEN 1.0 * active_30d / seats < 0.6 THEN 'under-used'
            WHEN 1.0 * active_30d / seats > 0.95 THEN 'nearly full'
            ELSE 'ok' END AS flag
FROM licenses
ORDER BY idle_usd_month DESC;

-- name: triage
SELECT i.id, i.failed_at, i.system, i.job, i.error, i.status, i.note,
       r.id AS runbook, r.title, r.safe_to_restart, r.steps
FROM incidents i
LEFT JOIN runbooks r ON regexp_matches(i.error, r.signature)
ORDER BY i.status <> 'open', i.failed_at;
