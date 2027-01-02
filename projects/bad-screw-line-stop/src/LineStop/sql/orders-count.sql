-- Units that took a step while a hold was open: the ids give the order of writing.
SELECT COUNT(*)
FROM record AS s
WHERE s.kind = 'step_done'
  AND EXISTS (SELECT 1 FROM record AS h
              WHERE h.unit = s.unit AND h.station <= s.station AND h.kind = 'hold' AND h.id < s.id
                AND NOT EXISTS (SELECT 1 FROM record AS r
                                WHERE r.kind = 'release' AND r.hold_id = h.id AND r.id < s.id));
