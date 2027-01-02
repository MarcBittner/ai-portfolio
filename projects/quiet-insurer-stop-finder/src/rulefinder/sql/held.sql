SELECT COUNT(*) FROM answers a
WHERE a.arrived_day <= :day
  AND a.billed - (SELECT COALESCE(SUM(r.amount), 0) FROM reductions r WHERE r.answer_id = a.answer_id) <> a.paid
