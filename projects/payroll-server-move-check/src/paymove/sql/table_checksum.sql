-- One table: how many rows, and a checksum over their content that does not depend on the order.
SELECT COUNT(*) AS ROW_COUNT, COALESCE(SUM(ORA_HASH(ROW_TEXT_HERE)), 0) AS CHECKSUM
FROM TABLE_NAME_HERE
