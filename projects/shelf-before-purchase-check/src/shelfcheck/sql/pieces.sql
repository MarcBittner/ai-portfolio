-- Layer 2: every list line in single pieces. The list itself (raw) is never changed.
-- A line with no sure case size keeps NULL pieces and stays out of the dollars.
CREATE VIEW pieces AS
SELECT line, firm, part_number,
       size                                   AS pieces_per_unit,
       price_cents,
       on_shelf * size                        AS shelf_pieces,
       used * size                            AS used_pieces_13_weeks,
       on_shelf * price_cents                 AS shelf_cents
FROM lines;
