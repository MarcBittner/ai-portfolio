-- Data vault: insert only. A satellite gets a row when the record's hashdiff is new.
INSERT INTO hub_customer
SELECT DISTINCT md5(payload->>'tax_id'), payload->>'tax_id', $batch, system FROM ods
WHERE entity = 'account' AND md5(payload->>'tax_id') NOT IN (SELECT customer_hk FROM hub_customer)
QUALIFY row_number() OVER (PARTITION BY payload->>'tax_id' ORDER BY system) = 1;

INSERT INTO sat_customer
SELECT DISTINCT md5(payload->>'tax_id'), system, payload->>'name', md5(system || (payload->>'name')), $batch
FROM ods o WHERE entity = 'account' AND NOT EXISTS
  (SELECT 1 FROM sat_customer s WHERE s.hashdiff = md5(o.system || (o.payload->>'name')));

INSERT INTO hub_contract
SELECT DISTINCT md5(key), key, $batch, system FROM ods
WHERE entity = 'contract' AND md5(key) NOT IN (SELECT contract_hk FROM hub_contract);

INSERT INTO sat_contract
SELECT md5(key), md5(payload->>'tax_id'), CAST(payload->>'rebate_rate' AS DECIMAL(6,4)),
  CAST(payload->>'effective_from' AS DATE), md5(concat_ws('|', key, payload->>'rebate_rate', payload->>'effective_from')),
  $batch
FROM ods o WHERE entity = 'contract' AND NOT EXISTS (SELECT 1 FROM sat_contract s
  WHERE s.hashdiff = md5(concat_ws('|', o.key, o.payload->>'rebate_rate', o.payload->>'effective_from')));

INSERT INTO hub_invoice_line
SELECT DISTINCT md5(key), key, $batch, system FROM ods
WHERE entity = 'invoice_line' AND md5(key) NOT IN (SELECT line_hk FROM hub_invoice_line);

INSERT INTO link_line_contract
SELECT DISTINCT md5(concat_ws('|', key, payload->>'contract')), md5(key), md5(payload->>'contract'),
  md5(payload->>'tax_id'), $batch
FROM ods WHERE entity = 'invoice_line'
  AND md5(concat_ws('|', key, payload->>'contract')) NOT IN (SELECT link_hk FROM link_line_contract);

INSERT INTO sat_invoice_line
SELECT md5(key), CAST(payload->>'sale_date' AS DATE), CAST(payload->>'amount' AS DECIMAL(12,2)), op = 'D', seq,
  md5(concat_ws('|', key, seq)), $batch
FROM ods o WHERE entity = 'invoice_line'
  AND md5(concat_ws('|', key, seq)) NOT IN (SELECT hashdiff FROM sat_invoice_line);
