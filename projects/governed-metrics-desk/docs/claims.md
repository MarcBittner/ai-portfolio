# Claims and what was run to check them

Run on this code with Python 3.13 and Chromium, on a local server. The model was a stand-in server that returned a chosen reply.

- "Factory 3 is at the top with 79.3% shipped on time." | src/metricsdesk/data.py:56 | opened the page in Chromium and read the first table
- "**Volume** and **Anomaly** fail, the banner says **Held**, and the answer below does not move." | src/metricsdesk/pipeline.py:81 | chose the load in Chromium, 2 checks failed, table still 91.6% and 79.3%; also pytest test_bad_load_is_held_and_reports_do_not_move
- "It goes from $1,199,102 of gross sales down to $1,078,808 of net revenue, one deduction at a time." | src/metricsdesk/semantic.py:45 | read the table in Chromium: 1,199,102 - 34,813 - 29,120 - 56,361 = 1,078,808
- "Four sample loads, one good and three broken, each run through seven checks" | src/metricsdesk/pipeline.py:15 | ran the four loads in Chromium and counted seven rows of checks
- "**The model picks, code writes the SQL.**" | src/metricsdesk/semantic.py:20 | stand-in model returned "sum(net); drop table published.daily_sales" as the metric: answer came from word matching, table intact
- "It can still pick the wrong number from the list, so the definition is printed above the result." | src/metricsdesk/semantic.py:100 | stand-in model returned orders for a question on tax: orders was shown with its definition
- "**Known gaps are refused before the model.**" | src/metricsdesk/semantic.py:96 | asked for profit margin with the stand-in model on: refused, model not used
- "A question about something missing from it, such as tax, can still get a defined number that does not answer it." | src/metricsdesk/metrics.yml:46 | asked "What is our tax bill?" with a stand-in model that returned orders: answered with orders. Without a model it was refused
- "**A load that fails a check stays out of the reports.**" | src/metricsdesk/pipeline.py:83 | pytest, three broken loads; each held and the total did not move
- "In a test, a load with more than a third of yesterday's orders missing still passed, and the returns feed has no freshness check." | dbt/tests/order_volume_is_normal.sql:9 | deleted rows after the load, 149 of 236 orders left: all seven checks passed; read orders_are_fresh.sql, it names orders and shipments
- "**Lists, questions and queries share one definition.**" | src/metricsdesk/semantic.py:15 | read each use of METRICS and SPLITS; pytest runs each number against each split
- "**Cost of a question:** reports read a daily summary of 13,134 rows, not the 24,056 orders behind it." | src/metricsdesk/pipeline.py:86 | read both counts under an answer in Chromium

## Not run

- The live address: this network refuses it. The Try it steps were done on a local server from the same code.
- The build of the `Dockerfile`: not tried. The commands under Run it were run.
- A real language model: none was reachable, a stand-in server was used.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are added later by a script.

## Unsure

Nothing left in the README.
