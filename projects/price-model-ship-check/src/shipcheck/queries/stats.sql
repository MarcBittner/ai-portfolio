grouped AS (
  SELECT kind, seller, cars, old_sum, new_sum FROM by_seller
  UNION ALL
  SELECT 'all', seller, sum(cars), sum(old_sum), sum(new_sum) FROM by_seller GROUP BY seller
),
total AS (
  SELECT kind, sum(cars) AS cars, sum(old_sum) / sum(cars) AS old_miss, sum(new_sum) / sum(cars) AS new_miss,
         (sum(new_sum) - sum(old_sum)) / sum(cars) AS difference, count(*) AS sellers
  FROM grouped GROUP BY kind
)
SELECT t.kind, t.cars, t.old_miss, t.new_miss, t.difference, t.sellers,
       -- squared standard error of the difference, with sellers as the groups
       sum((g.new_sum - g.old_sum - g.cars * t.difference) * (g.new_sum - g.old_sum - g.cars * t.difference))
         * t.sellers / (t.sellers - 1) / (t.cars * t.cars * 1.0) AS variance
FROM total t JOIN grouped g ON g.kind = t.kind
GROUP BY t.kind
