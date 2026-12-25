# Claims

- "The facts come from code." | src/clusterreview/report.py:17 | POST /api/report without a model
- "A model draft is screened." | src/clusterreview/report.py:72 | ran check() on four made drafts; pytest (20 passed)
- "A trend warns before the pager." | src/clusterreview/review.py:25 | ran signals()
- "A planned patch wave keeps the serving floor." | src/clusterreview/review.py:95 | ran patch_plan(4); test_patching_never_drains_below_serving_floor
- "Five of the six clusters are marked to act now." | src/clusterreview/review.py:140 | walked step 1
- "Under Security patch schedule, four hosts a night misses four deadlines." | src/clusterreview/review.py:99 | ran patch_plan(4)
- "One signal is already paging and four are on the way, each with an owner." | src/clusterreview/review.py:45 | walked step 2
- "Data: six clusters and 35 days of daily figures, built in code." | src/clusterreview/data.py:22 | read

- "Forecast: a slope under 0.2% of the threshold per day is treated as noise." | src/clusterreview/review.py:34 | read the code (limit * 0.002)

## Not run
- The live address accepted a model draft that the checker in this code rejects when run locally, so the live build may be older.

## Pictures
pending

## Unsure
none
