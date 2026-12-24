UPDATE price_request
SET status = ?, decided_by = ?, decided_at = CAST(CURRENT_TIMESTAMP AS TIMESTAMP)
WHERE request_id = ?
  AND status = 'open'
  AND request_id IN (
    SELECT request_id FROM v_request_access WHERE username = ? AND blocked_reason = ''
  );
