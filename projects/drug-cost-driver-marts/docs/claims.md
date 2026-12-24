# What backs the README

Each line: the sentence, where the code is, what was run.

- "Cleaning fixes only what has one right answer." | src/drugcost/pipeline.py:71 | pytest; browser walk with the Dostrel price; cut one price to 1/100: it was published, so the limit is stated
- "Each claim takes the price in effect on its fill date." | dbt/models/marts/fct_claim_fills.sql:15 | added a later price: Q2 list amounts did not move; added a price dated 1 May: they moved, so the limit is stated
- "Price, volume and mix add up to the change." | dbt/tests/drivers_add_up_to_the_change.sql:1 | pytest and `dbt build`; removed one drug's Q2 claims: the parts no longer add up, so the limit is stated
- "Masking reads a tag on the column." | src/drugcost/governance.py:12 | read the page in all three roles; passed a column with no tag: masked for the analyst
- "One Dostrel price is still about 31 times the last one, so publishing is blocked." | src/drugcost/pipeline.py:71 | browser walk: $19.40 to $608.19
- "Spend is up $154,957: price $55,669, volume $79,817 and mix $19,471." | dbt/models/marts/mart_cost_drivers.sql:19 | browser walk
- "Moving Arvelix pen to its lower-cost equivalent is worth $274,658 a quarter." | dbt/models/marts/mart_savings.sql:13 | browser walk
- "**Data:** 10,700 claims and 26 price rows, generated in `data.py`." | src/drugcost/app.py:31 | browser walk: the summary line on the page

## Not run

- The live address: the network of the machine that wrote this refuses it. The steps were walked on a local server.
- The Airflow DAG on a cluster: only its test was run, in its own environment.

## Pictures

- docs/main.webp and docs/after.webp are pending. They come from a script later.

## Unsure

- Nothing open.
