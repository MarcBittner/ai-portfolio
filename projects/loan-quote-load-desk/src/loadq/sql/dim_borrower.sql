-- Type 2 history: close the current row only when an attribute really changed, then open a new one.
UPDATE dim_borrower SET valid_to = s.changed_at, is_current = false
FROM stg_borrowers s
WHERE dim_borrower.borrower_id = s.borrower_id AND dim_borrower.is_current
  AND s.changed_at > dim_borrower.valid_from
  AND (dim_borrower.state <> s.state OR dim_borrower.credit_band <> s.credit_band);

INSERT INTO dim_borrower
SELECT (SELECT coalesce(max(borrower_key), 0) FROM dim_borrower) + row_number() OVER (ORDER BY s.borrower_id),
       s.borrower_id, s.state, s.credit_band,
       CASE WHEN EXISTS (SELECT 1 FROM dim_borrower d WHERE d.borrower_id = s.borrower_id)
            THEN s.changed_at ELSE TIMESTAMP '1900-01-01' END,
       NULL, true
FROM stg_borrowers s
WHERE NOT EXISTS (SELECT 1 FROM dim_borrower d WHERE d.borrower_id = s.borrower_id AND d.is_current);
