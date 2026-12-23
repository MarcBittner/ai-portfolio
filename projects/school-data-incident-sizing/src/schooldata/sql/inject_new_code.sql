-- A student system upgrade in the Coast region renamed tardy from T to TDY.
UPDATE landing_attendance SET code = 'TDY'
WHERE code = 'T'
  AND school_id IN (SELECT school_id FROM school WHERE region = 'Coast')
  AND school_date IN (SELECT school_date FROM calendar WHERE day_no > 14);
