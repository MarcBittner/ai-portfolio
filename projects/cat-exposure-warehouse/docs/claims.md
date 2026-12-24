# Claims in the README and what was run

The app was run locally from this folder with uvicorn and driven with Chromium. The attempts to break it changed the delivery files before the build.

- "It shows the published May numbers, with $858,200,000 as Insured value in force and 2 Zones above treaty limit." | src/catwarehouse/static/index.html:106 | opened the page: $858,200,000 and 2
- "It lists five failed checks with the rows behind them, and five rows under Rows that break a rule." | src/catwarehouse/pipeline.py:103 | Load June delivery: 5 passed, 5 failed, 4 models skipped, five rows listed
- "The run is marked Published, the same five rows are listed as held, and the insured value moves to $929,839,000." | src/catwarehouse/pipeline.py:110 | Hold bad rows and re-run: 10 of 10 passed, $929,839,000
- "It is blocked by one check, Premium ties to each sender's control total, which shows the declared and the received premium." | src/catwarehouse/dbt/tests/premium_ties_to_feed_control_totals.sql:17 | Load June resend: declared 1475616.02, received 1029549.46
- "A blocked load leaves the published numbers alone." | src/catwarehouse/pipeline.py:109 | the tiles stayed the same after both blocked loads; test_bad_delivery_leaves_published_numbers_alone
- "A wrong insured value on a row with the right premium still gets published." | src/catwarehouse/dbt/models/schema.yml:23 | multiplied one insured value by 100 in the May partner file: published, no failed check
- "A short file is caught by its total." | src/catwarehouse/dbt/tests/premium_ties_to_feed_control_totals.sql:15 | test_cut_off_file_stays_blocked_even_when_rows_are_held
- "A lost row passes if another row carries its premium." | src/catwarehouse/dbt/tests/premium_ties_to_feed_control_totals.sql:6 | removed one partner row and added its premium to another: published, no failed check
- "Held rows come with a reason." | src/catwarehouse/dbt/models/intermediate/int_rejected_rows.sql:15 | five rows, five reasons on the page
- "An unknown peril code blocks the load but is not on that list, so holding does not help." | src/catwarehouse/dbt/models/schema.yml:29 | set one cover code to XX and loaded with hold on: blocked by "Every peril is one we write", no row listed
- "A sender's odd format stays in one model." | src/catwarehouse/dbt/models/staging/stg_partner_bordereau.sql:15 | read the models; int_policies.sql and int_rejected_rows.sql each name both feeds, which is the limit
- "Size: 10 models, one seed with the treaty terms and 10 checks." | src/catwarehouse/pipeline.py:16 | a green run showed 10 models built and 10 checks passed
- "A delivery holds 390 to 420 policies from the insurer and up to 261 rows from the partner." | src/catwarehouse/feeds.py:44 | read: 232 or 260 partner rows, one more in June because it is sent twice, 180 in the cut-off file
- "The app clears its data there at each start." | src/catwarehouse/app.py:41 | read: start-up calls reset, which deletes the feeds, the state and the published file

pytest: 6 passed.

## Not run

- There is no live address. Commit ea24d246 removed the old link because it did not resolve and the demo is not hosted yet, so the badge and the bold line say so and link to Run it.
- The badge addresses: this network refuses them.
- The Docker image was not built.

## Pictures

Pending. They have to come from a local run while there is no live address. Suggested: main.webp is the page after opening; after.webp is the page after step 2.

## Unsure

None. If the demo has been hosted since commit ea24d246, change the badge and the bold line.
