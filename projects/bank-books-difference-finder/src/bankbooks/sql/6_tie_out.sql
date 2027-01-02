-- Step 6. Tie out in the accountant's form:
-- bank balance, less checks not cashed, equals books after corrections, plus what is left unexplained.
CREATE TABLE tie AS
SELECT
  (SELECT CAST(total(amount) AS INTEGER) FROM bank_line WHERE type IN ('OPENING', 'LINE')) AS bank,
  (SELECT amount FROM book_opening) + (SELECT CAST(total(amount) AS INTEGER) FROM book) AS books,
  (SELECT CAST(total(effect) AS INTEGER) FROM finding WHERE cause IN ('not_cashed', 'choose')) AS not_cashed,
  (SELECT CAST(total(effect) AS INTEGER) FROM finding
    WHERE cause IN ('not_entered', 'wrong_amount', 'not_paired', 'cards_open')) AS corrections,
  (SELECT CAST(total(effect) AS INTEGER) FROM finding WHERE cause = 'not_explained') AS unexplained;
