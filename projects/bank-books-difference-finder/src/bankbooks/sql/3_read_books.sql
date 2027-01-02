-- Step 3. Read the shop's books. Money is whole cents everywhere.
CREATE TABLE book AS
SELECT CAST(entry_id AS INTEGER) AS entry_id, date(date) AS day, kind, NULLIF(check_no, '') AS check_no,
       party, CAST(REPLACE(amount_text, '.', '') AS INTEGER) AS amount
FROM raw_books WHERE kind <> 'opening';

CREATE TABLE book_opening AS
SELECT CAST(REPLACE(amount_text, '.', '') AS INTEGER) AS amount FROM raw_books WHERE kind = 'opening';
