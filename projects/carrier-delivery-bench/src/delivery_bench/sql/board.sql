SELECT e.id, w.week,
       coalesce(sum(b.hours), 0)::int AS hours,
       coalesce(jsonb_agg(jsonb_build_object('label', b.label, 'kind', b.kind, 'hours', b.hours) ORDER BY b.id)
                FILTER (WHERE b.hours > 0), '[]') AS items
FROM engineer e
CROSS JOIN generate_series(1, %(weeks)s) AS w(week)
LEFT JOIN booking b ON b.engineer_id = e.id AND b.week = w.week
GROUP BY e.id, w.week
ORDER BY e.id, w.week
