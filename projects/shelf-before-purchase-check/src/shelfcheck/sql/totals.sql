-- Nothing may get lost: pieces and dollars on the shelf, per firm, before joining and after it.
WITH before AS (
    SELECT firm, COUNT(*) AS numbers, TOTAL(shelf_pieces) AS pieces, SUM(shelf_cents) AS cents
    FROM pieces GROUP BY firm
), product_stock AS (
    SELECT o.product, p.firm, COUNT(*) AS numbers, TOTAL(p.shelf_pieces) AS pieces, SUM(p.shelf_cents) AS cents
    FROM old_numbers o JOIN pieces p ON p.firm = o.firm AND p.part_number = o.part_number
    GROUP BY o.product, p.firm
), after AS (
    SELECT firm, SUM(numbers) AS numbers, TOTAL(pieces) AS pieces, SUM(cents) AS cents
    FROM product_stock GROUP BY firm
)
SELECT b.firm, b.numbers, COALESCE(a.numbers, 0), b.pieces, COALESCE(a.pieces, 0), b.cents, COALESCE(a.cents, 0)
FROM before b LEFT JOIN after a ON a.firm = b.firm
ORDER BY b.firm;
