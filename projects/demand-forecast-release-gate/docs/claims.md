# Claims checked for the README

- "Models are ranked in money." | src/forecastgate/pipeline.py:91 | test_cost_charges_shortage_and_waste_separately passed
- "The backtest does not see the days it scores." | src/forecastgate/pipeline.py:108 | test_backtest_never_trains_on_the_days_it_scores passed
- "A cheaper model still waits for a person." | src/forecastgate/pipeline.py:218 | live run registered v2 as PendingManualApproval
- "Drift is judged on unseen days." | src/forecastgate/pipeline.py:247 | live alarm at 2.71 times after a demand shift
- "It must be 3 percent cheaper with no product more than 10 percent worse." | src/forecastgate/pipeline.py:19 | read run_pipeline
- "The limit: the alarm waits until that ratio passes 1.25." | src/forecastgate/pipeline.py:21 | read monitoring
- "**Gate:** only the cheapest candidate is tested against the two limits." | src/forecastgate/pipeline.py:191 | read run_pipeline
- "**Shared state:** one registry and endpoint for all visitors. After three advances the sample data ends." | src/forecastgate/data.py:13 | LIVE_LIMIT 168 over LIVE_BLOCK 56
- "The distributor, products and orders are invented." | src/forecastgate/data.py:53 | read data.py

- "A drift alarm lists products whose demand moved more than 20 percent." | src/forecastgate/pipeline.py:251 | live run listed three products at 36 to 55 percent

## Not run

Nothing.

## Pictures

Pending.

## Unsure

None.
