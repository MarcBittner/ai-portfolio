-- One statement: it looks for an open hold at the moment it writes, not when the screen was opened.
INSERT INTO record (press_key, unit, station, kind, who, at, note)
SELECT $key, $unit, $station, 'step_done', $who, $at, $note
WHERE NOT EXISTS (SELECT 1 FROM record WHERE unit = $unit AND station = $station AND kind = 'step_done')
  AND ($station = 1 OR EXISTS (SELECT 1 FROM record WHERE unit = $unit AND station = $station - 1 AND kind = 'step_done'))
  -- Station 3 is the screw: it is done only after a reading that passed, or a repair.
  AND ($station <> 3 OR EXISTS (SELECT 1 FROM record WHERE unit = $unit AND station = 3
                                AND kind IN ('reading', 'repair') AND verdict = 'Go'))
  /* hold */
  AND NOT EXISTS (SELECT 1 FROM record AS h
                  WHERE h.unit = $unit AND h.station <= $station AND h.kind = 'hold'
                    AND NOT EXISTS (SELECT 1 FROM record AS r WHERE r.kind = 'release' AND r.hold_id = h.id))
  /* end hold */;
