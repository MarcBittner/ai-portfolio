-- Step 5. Give every line that pairing left over one cause. The causes are rules, tried in this order.
-- "effect" is the share of the difference (bank minus books) that the finding stands for.
CREATE TABLE open_bank AS
SELECT * FROM line WHERE id NOT IN (SELECT bank_id FROM pair) AND id NOT IN (SELECT id FROM unclear_bank);
CREATE TABLE open_book AS
SELECT * FROM book WHERE entry_id NOT IN (SELECT entry_id FROM pair) AND entry_id NOT IN (SELECT id FROM unclear_book);
CREATE TABLE finding (cause TEXT, bank_id INTEGER, entry_id INTEGER, check_no TEXT, party TEXT, day TEXT,
                      bank_amount INTEGER, book_amount INTEGER, effect INTEGER, items INTEGER DEFAULT 1,
                      unit_amount INTEGER);

-- Same check number, another amount: entered wrongly. Paired by number or still open.
INSERT INTO finding (cause, bank_id, entry_id, check_no, party, day, bank_amount, book_amount, effect)
SELECT 'wrong_amount', l.id, k.entry_id, k.check_no, k.party, k.day, l.amount, k.amount, l.amount - k.amount
FROM pair p JOIN line l ON l.id = p.bank_id JOIN book k ON k.entry_id = p.entry_id
WHERE l.check_no = k.check_no AND l.amount <> k.amount;

INSERT INTO finding (cause, bank_id, entry_id, check_no, party, day, bank_amount, book_amount, effect)
WITH both_open AS (
  SELECT l.id, k.entry_id, k.check_no, k.party, k.day, l.amount AS bank_amount, k.amount AS book_amount,
         row_number() OVER (PARTITION BY l.id ORDER BY k.day, k.entry_id) AS for_bank,
         row_number() OVER (PARTITION BY k.entry_id ORDER BY l.day, l.id) AS for_book
  FROM open_bank l JOIN open_book k ON k.check_no = l.check_no
  WHERE l.amount <> k.amount
)
SELECT 'wrong_amount', id, entry_id, check_no, party, day, bank_amount, book_amount, bank_amount - book_amount
FROM both_open WHERE for_bank = 1 AND for_book = 1;

DELETE FROM open_bank WHERE id IN (SELECT bank_id FROM finding);
DELETE FROM open_book WHERE entry_id IN (SELECT entry_id FROM finding);

-- Card sales that the rule did not add up: one finding for all of them.
INSERT INTO finding (cause, bank_amount, book_amount, effect, items, unit_amount)
SELECT 'cards_open', bank, books, bank - books, n, at_bank FROM (
  SELECT (SELECT CAST(total(amount) AS INTEGER) FROM open_bank WHERE description LIKE 'CARD%') AS bank,
         (SELECT CAST(total(amount) AS INTEGER) FROM open_book WHERE kind = 'card') AS books,
         (SELECT count(*) FROM open_bank WHERE description LIKE 'CARD%')
           + (SELECT count(*) FROM open_book WHERE kind = 'card') AS n,
         (SELECT count(*) FROM open_bank WHERE description LIKE 'CARD%') AS at_bank
) WHERE n > 0;
DELETE FROM open_bank WHERE description LIKE 'CARD%';
DELETE FROM open_book WHERE kind = 'card';

-- On both sides with the same amount, but the rule did not pair them.
CREATE TABLE missed AS
WITH banks AS (
  SELECT *, row_number() OVER (PARTITION BY amount ORDER BY day, check_no, id) AS place FROM open_bank
),
books AS (
  SELECT *, row_number() OVER (PARTITION BY amount ORDER BY day, check_no, entry_id) AS place FROM open_book
)
SELECT l.id, k.entry_id, l.amount FROM banks l JOIN books k ON k.amount = l.amount AND k.place = l.place
WHERE NOT (:numbers AND l.check_no IS NOT NULL AND k.check_no IS NOT NULL AND l.check_no <> k.check_no);

INSERT INTO finding (cause, bank_amount, book_amount, effect, items)
SELECT 'not_paired', sum(amount), sum(amount), 0, count(*) FROM missed HAVING count(*) > 0;
DELETE FROM open_bank WHERE id IN (SELECT id FROM missed);
DELETE FROM open_book WHERE entry_id IN (SELECT entry_id FROM missed);

-- Not cashed: a check in the books, written in the last 10 days, whose number no open bank line carries.
INSERT INTO finding (cause, entry_id, check_no, party, day, book_amount, effect)
SELECT 'not_cashed', entry_id, check_no, party, day, amount, -amount FROM open_book
WHERE kind = 'check' AND day >= date(:last_day, '-9 days')
  AND check_no NOT IN (SELECT check_no FROM open_bank WHERE check_no IS NOT NULL);
DELETE FROM open_book WHERE entry_id IN (SELECT entry_id FROM finding);

-- Not entered: at the bank, and nothing in the books could be its partner.
INSERT INTO finding (cause, bank_id, check_no, party, day, bank_amount, effect)
SELECT 'not_entered', id, check_no, description, day, amount, amount FROM open_bank
WHERE check_no IS NULL OR check_no NOT IN (SELECT check_no FROM book WHERE check_no IS NOT NULL);
DELETE FROM open_bank WHERE id IN (SELECT bank_id FROM finding);

-- A person has to choose: equal claims, one finding per amount.
INSERT INTO finding (cause, bank_amount, book_amount, party, effect, items, unit_amount)
WITH claims AS (
  SELECT amount, 1 AS at_bank, NULL AS party FROM line WHERE id IN (SELECT id FROM unclear_bank)
  UNION ALL
  SELECT amount, 0, party FROM (
    SELECT amount, party FROM book WHERE entry_id IN (SELECT id FROM unclear_book) ORDER BY party)
)
SELECT 'choose', amount * sum(at_bank), amount * sum(1 - at_bank),
       group_concat(party, ' or '), amount * (2 * sum(at_bank) - count(*)), count(*) - sum(at_bank), amount
FROM claims GROUP BY amount;

-- What fits no rule is said so, one by one.
INSERT INTO finding (cause, bank_id, check_no, party, day, bank_amount, effect)
SELECT 'not_explained', id, check_no, description, day, amount, amount FROM open_bank;
INSERT INTO finding (cause, entry_id, check_no, party, day, book_amount, effect)
SELECT 'not_explained', entry_id, check_no, party, day, amount, -amount FROM open_book;
