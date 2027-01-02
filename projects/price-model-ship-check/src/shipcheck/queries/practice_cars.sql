WITH by_seller AS (
  SELECT kind, seller, cars, old_sum, new_sum FROM practice_sums WHERE release_no = :release
),
