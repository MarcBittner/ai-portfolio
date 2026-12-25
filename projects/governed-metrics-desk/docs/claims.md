# Claims and what was run to check them

Run on this code with Chromium on the live address, and on local servers with Python 3.13 and 3.11. For the model, a stand-in server returned a chosen reply.

- "Without a model, Factory 3 is at the top with 79.3% shipped on time." | src/metricsdesk/data.py:56 | live page in Chromium, first table
- "**Volume** and **Anomaly** fail, the banner says **Held**, and the answer below does not move." | src/metricsdesk/pipeline.py:81 | live page: chose the load, 2 checks failed, table still 91.6% and 79.3%; also pytest test_bad_load_is_held_and_reports_do_not_move
- "It goes from $1,199,102 of gross sales down to $1,078,808 of net revenue, one deduction at a time." | src/metricsdesk/semantic.py:45 | live table: 1,199,102 - 34,813 - 29,120 - 56,361 = 1,078,808
- "The answer and the list of requests are cleared too." | src/metricsdesk/web/index.html:137 | live page: pressed Reset, answer area empty, list showed "None yet"
- "Four sample loads, one good and three broken, each run through seven checks" | src/metricsdesk/pipeline.py:15 | four loads in the live list, seven rows of checks; pytest for the three broken ones
- "The last five questions of up to 200 characters that got no number" | src/metricsdesk/app.py:50 | sent eight refused questions, overview returned the latest five; a 201-character one got 422 and was not listed
- "**The model picks, code writes the SQL.**" | src/metricsdesk/semantic.py:100 | stand-in returned "sum(net); drop table published.daily_sales" as the metric: word matching answered, later queries still ran
- "If one of the three is not one the app defines, its answer is dropped and word matching reads the question." | src/metricsdesk/semantic.py:100 | stand-in returned weeks 8, an unknown split, a missing split, a list, plain garbage: all answered by word matching
- "A model can still pick the wrong number from the list, so the definition is printed above the result." | src/metricsdesk/web/index.html:118 | stand-in returned orders for a question on tax: answered with orders; the page draws label and definition first
- "If it answers that no number fits, word matching still tries." | src/metricsdesk/semantic.py:100 | stand-in returned {"metric":null} for "revenue by region": answered with net revenue
- "**Listed gap words are refused before the model.**" | src/metricsdesk/semantic.py:96 | asked for profit margin with the stand-in on, which was set to return orders: refused
- "A listed word with a letter a to z right before or after it is not matched: without a model, "What are our sales margins?" is answered with net revenue." | src/metricsdesk/semantic.py:58 | without a model: "sales margins" answered net revenue, "margin2" and "profit_center" refused
- "**A load that fails a check stays out of the reports.**" | src/metricsdesk/pipeline.py:81 | pytest, three broken loads; each held and the total did not move
- "In a test, a load with more than a third of yesterday's orders missing still passed, and the returns feed has no freshness check." | dbt/tests/order_volume_is_normal.sql:9 | deleted rows after the load, 149 of 236 orders left: all seven checks passed (147 left: Volume failed); read orders_are_fresh.sql, it names orders and shipments
- "**Lists and questions share the numbers and splits.**" | src/metricsdesk/semantic.py:15 | read each use of METRICS and SPLITS; pytest runs each number against each split; periods at semantic.py:17 and web/index.html:67
- "The table under **Why two reports disagree** has its own query, which also adds up cancelled orders, discounts and refunds." | src/metricsdesk/semantic.py:50 | read bridge(); the table showed the three rows on the live page
- "With a model on, a question sent to it carries the `X-Forwarded-For` text before the first comma, or "anon" without that header." | src/metricsdesk/app.py:84 | stand-in recorded the visitor id: "anon" with no header, "1.2.3.4" for "1.2.3.4, 5.6.7.8", empty for ", 5.6.7.8"
- "**Questions:** up to 200 characters." | src/metricsdesk/app.py:34 | 200 characters got 200, 201 got 422
- "There are no filters, and the period is 4 or 13 weeks." | src/metricsdesk/semantic.py:17 | read query(): the only condition is the date range
- "Without a model, "revenue in Canada" and "revenue last year" both get the last 4 weeks for all regions." | src/metricsdesk/semantic.py:74 | asked both: 4 weeks, total 1,078,808, same as all regions
- "**Cost:** reports read a daily summary of 13,134 rows, not the 24,056 orders behind it." | src/metricsdesk/pipeline.py:86 | read both counts under an answer on the live page

## Not run

- The build of the `Dockerfile`: not tried.
- The commands under Run it were run on a copy of the project with a scratch `METRICS_DB` and port 8103, not the default database path and port 8080.
- A real language model: none was used, a stand-in server was.
- The check's address test for the two links to the code host: this network answers 403 there.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are added later by a script.

## Unsure

Nothing left in the README.
