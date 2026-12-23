INSERT INTO fact_quote
SELECT q.quote_id, q.borrower_id, d.borrower_key, q.quoted_at, q.premium, q.bound
FROM stg_quotes q
JOIN dim_borrower d ON d.borrower_id = q.borrower_id
  AND q.quoted_at >= d.valid_from AND q.quoted_at < coalesce(d.valid_to, TIMESTAMP '9999-01-01')
ON CONFLICT (quote_id) DO NOTHING;
