# Eval report

Offline rules planner, 3 goals x 4 page versions. Cache is recorded on the original page, then replayed.

| Page version | Cold plan | Cache, no healing | Cache + healing |
|---|---|---|---|
| original | 3/3 | 3/3 | 3/3 |
| renamed | 3/3 | 0/3 | 3/3 |
| restructured | 3/3 | 0/3 | 3/3 |
| menu | 3/3 | 1/3 | 3/3 |
| all | 12/12 | 4/12 | 12/12 |

| Arm | Perceptions (page reads) | Decisions (model-shaped calls) |
|---|---|---|
| cold | 34 | 34 |
| cache-no-heal | 0 | 0 |
| cache-heal | 25 | 11 |

Repairs by tier (cache + healing): renamed 2, locator-drift 14, replanned 2
Wrong-expectation controls that failed as they should: 4/4

Regression gate: PASS
