-- The oldest hold on this unit, at this station or one before it, that nobody has released.
SELECT h.id, h.who, h.rule, h.station
FROM record AS h
WHERE h.unit = $unit AND h.station <= $station AND h.kind = 'hold'
  AND NOT EXISTS (SELECT 1 FROM record AS r WHERE r.kind = 'release' AND r.hold_id = h.id)
ORDER BY h.id
LIMIT 1;
