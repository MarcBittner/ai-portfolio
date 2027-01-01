-- Layer 3: one product for all lines that are linked, and one row for every old number.
-- "link" holds the pairs the rules or the visitor joined, in both directions.
INSERT INTO old_numbers (firm, part_number, line, product)
WITH RECURSIVE reach(line, other) AS (
    SELECT line, line FROM lines
    UNION
    SELECT reach.line, link.b FROM reach JOIN link ON link.a = reach.other
)
SELECT lines.firm, lines.part_number, lines.line, MIN(reach.other)
FROM reach JOIN lines ON lines.line = reach.line
GROUP BY lines.line;
