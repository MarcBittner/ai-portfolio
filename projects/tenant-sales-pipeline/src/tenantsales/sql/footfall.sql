SELECT mall_id, event_minute DIV 60 AS hour, sum(visitors) AS visitors
FROM door_events
GROUP BY mall_id, event_minute DIV 60
ORDER BY mall_id, hour
