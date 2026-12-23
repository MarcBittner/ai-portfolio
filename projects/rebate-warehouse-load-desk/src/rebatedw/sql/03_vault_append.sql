INSERT INTO sat_invoice_line
SELECT md5(key), CAST(payload->>'sale_date' AS DATE), CAST(payload->>'amount' AS DECIMAL(12,2)), false, seq,
  md5(concat_ws('|', key, seq)), $batch
FROM ods WHERE entity = 'invoice_line' AND batch = $batch;
