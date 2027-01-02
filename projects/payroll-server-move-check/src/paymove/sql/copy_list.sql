-- The list written in the same read transaction as the copy. Our own table.
SELECT TABLE_NAME, COLUMN_LIST, ROW_COUNT, CHECKSUM
FROM CUT_COPY_LIST
ORDER BY TABLE_NAME
