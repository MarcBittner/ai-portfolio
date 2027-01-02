-- Step 4. Pair each payment in the books with at most one line at the bank, and the other way round.
-- A rule is a list of passes. Each pass repeats its round until no pair is added.
-- Lines that nothing can tell apart form one class, so the order of the rows never decides.

-- @setup
CREATE TABLE line AS SELECT line_no AS id, day, check_no, amount, description FROM bank_line WHERE type = 'LINE';
CREATE UNIQUE INDEX line_id ON line (id);
CREATE UNIQUE INDEX book_id ON book (entry_id);
CREATE INDEX line_amount_day ON line (amount, day);
CREATE INDEX book_amount_day ON book (amount, day);
CREATE TABLE pair (bank_id INTEGER NOT NULL, entry_id INTEGER PRIMARY KEY, pass TEXT NOT NULL);
CREATE INDEX pair_bank ON pair (bank_id);
CREATE TABLE unclear_bank (id INTEGER PRIMARY KEY);
CREATE TABLE unclear_book (id INTEGER PRIMARY KEY);
-- What is still open, as classes. A unit is one entry, or one day's card sales together.
CREATE TABLE bank_m (key TEXT, id INTEGER, day TEXT, check_no TEXT, amount INTEGER);
CREATE TABLE book_m (key TEXT, unit TEXT, sort TEXT, id INTEGER, day TEXT, check_no TEXT, amount INTEGER);
CREATE TABLE cand (bank_key TEXT, book_key TEXT, dist INTEGER);

-- @number
-- The same check number. An entry with another amount is still that check.
INSERT INTO bank_m
SELECT check_no || '|' || amount || '|' || day, id, day, check_no, amount FROM line
WHERE check_no IS NOT NULL AND id NOT IN (SELECT bank_id FROM pair) AND id NOT IN (SELECT id FROM unclear_bank);
INSERT INTO book_m
SELECT check_no || '|' || amount || '|' || day, entry_id, check_no || '|' || party || '|' || entry_id, entry_id,
       day, check_no, amount
FROM book
WHERE check_no IS NOT NULL AND entry_id NOT IN (SELECT entry_id FROM pair)
  AND entry_id NOT IN (SELECT id FROM unclear_book);
INSERT INTO cand
SELECT DISTINCT b.key, k.key,
       (b.amount <> k.amount) * 1000 + CAST(abs(julianday(b.day) - julianday(k.day)) AS INTEGER)
FROM bank_m b JOIN book_m k ON k.check_no = b.check_no AND (b.amount < 0) = (k.amount < 0);

-- @card
-- A day's card sales added up, against one card line at the bank on that day or up to 5 days later.
INSERT INTO bank_m
SELECT amount || '|' || day, id, day, check_no, amount FROM line
WHERE description LIKE 'CARD%' AND id NOT IN (SELECT bank_id FROM pair) AND id NOT IN (SELECT id FROM unclear_bank);
INSERT INTO book_m
SELECT day, day, day, entry_id, day, NULL, sum(amount) OVER (PARTITION BY day) FROM book
WHERE kind = 'card' AND entry_id NOT IN (SELECT entry_id FROM pair) AND entry_id NOT IN (SELECT id FROM unclear_book);
CREATE INDEX IF NOT EXISTS book_m_amount ON book_m (amount);
INSERT INTO cand
SELECT DISTINCT b.key, k.key, CAST(julianday(b.day) - julianday(k.day) AS INTEGER)
FROM bank_m b JOIN book_m k ON k.amount = b.amount
WHERE b.day BETWEEN k.day AND date(k.day, '+5 days');

-- @amount
-- The same amount, days at most :tolerance apart. With :numbers on, two different numbers never pair.
INSERT INTO bank_m
SELECT amount || '|' || day || '|' || (:numbers AND check_no IS NOT NULL), id, day, check_no, amount FROM line
WHERE id NOT IN (SELECT bank_id FROM pair) AND id NOT IN (SELECT id FROM unclear_bank);
INSERT INTO book_m
SELECT amount || '|' || day || '|' || (:numbers AND check_no IS NOT NULL), entry_id,
       ifnull(check_no, '') || '|' || party || '|' || entry_id, entry_id, day, check_no, amount
FROM book
WHERE entry_id NOT IN (SELECT entry_id FROM pair) AND entry_id NOT IN (SELECT id FROM unclear_book);
CREATE INDEX IF NOT EXISTS book_m_amount ON book_m (amount, day);
INSERT INTO cand
SELECT DISTINCT b.key, k.key, CAST(abs(julianday(b.day) - julianday(k.day)) AS INTEGER)
FROM bank_m b JOIN book_m k
  ON k.amount = b.amount AND k.day BETWEEN date(b.day, -:tolerance || ' days') AND date(b.day, :tolerance || ' days')
WHERE NOT (:numbers AND b.check_no IS NOT NULL AND k.check_no IS NOT NULL);

-- @round
-- Two classes pair when each is the other's only nearest candidate.
CREATE TEMP TABLE sure AS
WITH ranked AS (
  SELECT bank_key, book_key,
         rank() OVER (PARTITION BY bank_key ORDER BY dist) AS for_bank,
         rank() OVER (PARTITION BY book_key ORDER BY dist) AS for_book
  FROM cand
),
alone AS (
  SELECT bank_key, book_key, for_bank, for_book,
         sum(for_bank = 1) OVER (PARTITION BY bank_key) AS bank_ties,
         sum(for_book = 1) OVER (PARTITION BY book_key) AS book_ties
  FROM ranked
)
SELECT bank_key, book_key FROM alone
WHERE for_bank = 1 AND for_book = 1 AND bank_ties = 1 AND book_ties = 1;

CREATE TEMP TABLE size AS
SELECT s.bank_key, s.book_key,
       (SELECT count(*) FROM bank_m WHERE key = s.bank_key) AS banks,
       (SELECT count(DISTINCT unit) FROM book_m WHERE key = s.book_key) AS units
FROM sure s;

-- Fewer lines at the bank than payments that could be meant: a person has to choose.
INSERT INTO unclear_bank SELECT b.id FROM bank_m b JOIN size s ON s.bank_key = b.key WHERE s.units > s.banks;
INSERT INTO unclear_book SELECT k.id FROM book_m k JOIN size s ON s.book_key = k.key WHERE s.units > s.banks;

INSERT INTO pair (bank_id, entry_id, pass)
WITH banks AS (
  SELECT key, id, row_number() OVER (PARTITION BY key ORDER BY check_no, id) AS place FROM bank_m
),
books AS (
  SELECT key, id, dense_rank() OVER (PARTITION BY key ORDER BY sort) AS place FROM book_m
)
SELECT banks.id, books.id, :pass
FROM size s
JOIN banks ON banks.key = s.bank_key
JOIN books ON books.key = s.book_key AND books.place = banks.place
WHERE s.units <= s.banks;

DROP TABLE sure;
DROP TABLE size;

-- @ties
-- No class has a single nearest candidate left: the closest ones have an equal claim. Do not choose.
CREATE TEMP TABLE tied AS SELECT bank_key, book_key FROM cand WHERE dist = (SELECT min(dist) FROM cand);
INSERT INTO unclear_bank SELECT DISTINCT id FROM bank_m WHERE key IN (SELECT bank_key FROM tied);
INSERT INTO unclear_book SELECT DISTINCT id FROM book_m WHERE key IN (SELECT book_key FROM tied);
DROP TABLE tied;
