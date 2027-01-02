-- Both versions price the same cars. The miss is the distance from the paid price, in percent of it.
WITH car AS (
  SELECT c.kind, c.seller,
         100.0 * abs(o.price - c.paid) / c.paid AS old_miss,
         100.0 * abs(n.price - c.paid) / c.paid AS new_miss
  FROM test_cars c
  JOIN prices o ON o.car_id = c.car_id AND o.version = 'present'
  JOIN prices n ON n.car_id = c.car_id AND n.version = :version
),
-- Cars of one seller are alike, so each seller is one unit of evidence.
by_seller AS (
  SELECT kind, seller, count(*) AS cars, sum(old_miss) AS old_sum, sum(new_miss) AS new_sum
  FROM car GROUP BY kind, seller
),
