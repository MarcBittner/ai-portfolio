-- Net the pharmacy transactions: B1 bills a fill, B2 takes it back.
-- One prescription on one date is one fill, however often it was billed again. The last line wins.
CREATE VIEW billed AS
SELECT member_id, rx_number, fill_date, drug,
       (SELECT t.days_supply FROM tx t
         WHERE t.member_id = tx.member_id AND t.rx_number = tx.rx_number AND t.fill_date = tx.fill_date AND t.type = 'B1'
         ORDER BY t.line DESC LIMIT 1) AS days_supply,
       sum(type = 'B1') AS bills,
       sum(type = 'B2') AS reversals,
       (SELECT t.type FROM tx t
         WHERE t.member_id = tx.member_id AND t.rx_number = tx.rx_number AND t.fill_date = tx.fill_date
         ORDER BY t.line DESC LIMIT 1) AS last_type
FROM tx
GROUP BY member_id, rx_number, fill_date, drug;

CREATE VIEW fills AS
SELECT b.member_id, c.measure, b.drug, b.rx_number, b.fill_date, b.days_supply,
       b.last_type = 'B2' AS reversed
FROM billed b
JOIN drug_class c ON c.drug = b.drug
WHERE b.bills > 0
ORDER BY b.member_id, c.measure, b.fill_date, b.rx_number;
