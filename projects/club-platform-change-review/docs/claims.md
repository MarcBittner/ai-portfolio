# Claims in the README of club-platform-change-review

- "The bill is arithmetic you can check. Each line is a quantity times a price from one table in Pricing.php. No language model is involved. The prices are typed in and approximate, so they go stale when the cloud provider changes them." | src/CostEstimator.php:27, src/Pricing.php:6 | Pressed Estimate cost in the local app and recomputed the application task line by hand: 16 x (0.5 x 0.04048 + 0.004445) x 730 = 288.32, as shown
- "The database size follows the load. Peak requests times queries per request, less what the cache takes, picks the smallest class that fits. The cache is assumed to take 80%. Above the largest class in the table, the page still picks that class and gives no warning." | src/CostEstimator.php:19, src/CostEstimator.php:18, src/CostEstimator.php:69 | Local app: 5400 queries/s without the cache, 1080 with it, class two sizes smaller. Called pickRds with 50000: it returned the largest class, no warning
- "Index advice follows one order. Columns compared with = come first, then one range column, then the sort column. This holds for one table with conditions joined by AND. It reads a BETWEEN range but misses most ranges written with > or <. Queries with OR or a JOIN are not understood and can come back as acceptable." | src/QueryReviewer.php:64, src/QueryReviewer.php:40, src/QueryReviewer.php:28 | Reviewed a query with a BETWEEN range written between two equalities: the index put the range after both. With tee_date > 5 or tee_date >= and a quoted value the range was left out of the index, because the pattern wants a word character right after the sign; tee_date >5 was read. Reviewed one query with OR and one with JOIN: both came back "acceptable", which is the limit stated
- "The decision record names what blocks the change. It counts the queries that must change before launch and prints the suggested index for each. It reviews the four sample queries, not the text you typed." | src/AdrWriter.php:55, src/App.php:85 | Wrote the record in the local app after typing another query: it still listed the four sample tables
- "The table compares today with the change, and ends with a delta of +$2,788.22 per month." | src/CostEstimator.php:89 | Pressed Estimate cost in the local app: +$2,788.22
- "The cache is assumed to take 80%." | src/CostEstimator.php:18 | Read the line: the hit rate is at least 0.8 when the cache is on
- "12 tests cover the estimate, the query review and the routes." | tests/AppTest.php:12, tests/CostEstimatorTest.php:11, tests/QueryReviewerTest.php:12 | vendor/bin/phpunit: OK (12 tests, 28 assertions)
- "A savings plan takes 30% off tasks and database." | src/Pricing.php:18 | PHPUnit testSavingsPlanOnlyDiscountsComputeAndDatabase passed
- "The delta falls to +$497.12." | src/CostEstimator.php:89 | Called compare with both options on: 497.12
- "With the cache the database needs a class two sizes smaller, which saves more than the cache costs." | src/CostEstimator.php:21, src/CostEstimator.php:35 | Called compare with the cache alone: db.r6g.4xlarge became db.r6g.xlarge, 3036.80 fell to 759.20, the cache added 300.76, and the delta was 811.38
- "The savings plan takes off another $314.26." | src/CostEstimator.php:47 | Called compare with both options on: savings_plan_discount 314.26, which is 811.38 less 497.12

## Not run

- No live address: the project list marks this project as not live, and the old README names no address. The README says so and points to Run it. The Try it steps were done on a local container.
- Everything under Run it was run. The build and the Composer command needed this sandbox's proxy certificate, added outside the project.

## Pictures

- docs/main.webp and docs/after.webp are pending: a later script takes them. None were made here.

## Unsure

- Nothing left in the README that could not be shown in the code or a local run.
