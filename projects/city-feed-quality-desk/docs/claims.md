# Claims in the README and what was run

The app was run locally from this folder with uvicorn and driven with Chromium.

- "Harbour East changes to Send a crew: two sensors are low, two people called about a leak, and no work order is open." | src/cityfeeds/dbt/models/marts/zone_status.sql:24 | Reset, Receive next hour: 32 psi, 2 low sensors, 2 leak calls, 0 orders, Send a crew
- "Five bad rows appear under Quarantined rows, each with its reason." | src/cityfeeds/dbt/models/quarantine/quarantine.sql:1 | counted five rows with five different reasons
- "Westfield says Watch, and its pressure is marked as old." | src/cityfeeds/platform.py:156 | second delivery: 10 rows held, missing psi, new pressure_kpa; Westfield Watch, 09:00 (old)
- "The held readings are converted and loaded, and Westfield changes to Send a crew." | src/cityfeeds/platform.py:103 | after approval: 27.5 psi, Send a crew
- "The Access log lists both views." | src/cityfeeds/platform.py:192 | two rows, masked and shown
- "A batch with changed columns is held whole." | src/cityfeeds/platform.py:75 | the renamed batch loaded no row; a batch with the column named PSI was held too; the check reads the first row of a batch
- "Of 10 kPa values sent as `psi`, three reached the board." | src/cityfeeds/dbt/models/staging/checked_pressure.sql:5 | sent the 10:00 batch that way: 7 of 10 rows in quarantine as outside 0 to 200 psi; one Harbour East and two Westfield rows counted, and Westfield showed 189.6 psi
- "Bad rows are set aside with a reason." | src/cityfeeds/dbt/models/staging/checked_pressure.sql:6 | the call T-1005 for "Harbor E." is quarantined as "zone not in asset register" and Harbour East counts 2 calls, not 3
- "The board changes only when the dbt tests pass." | src/cityfeeds/platform.py:134 | test_failed_dbt_test_keeps_the_last_published_board: a zone without readings fails the build and the board stays
- "Lineage comes from dbt itself." | src/cityfeeds/platform.py:168 | Show lineage lists zone_status and quarantine down to the raw tables; test_lineage_reaches_the_raw_feeds
- "Callers stay masked unless the role may see them." | src/cityfeeds/platform.py:188 | as analyst: "O. H." and "***-**08"; as supervisor: full names; picked the role without signing in
- "The only mapping that can be approved is the one from kPa to psi." | src/cityfeeds/platform.py:106 | a second approval answers 409
- "A delivery runs 8 dbt models and 10 dbt tests." | src/cityfeeds/platform.py:131 | the page and /api/state show 8 models and 10 of 10 tests after a delivery

pytest: 7 passed.

## Not run

- The live address and the badge addresses: this network refuses them. The Try it steps were done on a local run instead.

## Pictures

Pending. Suggested: main.webp is the top of the page after step 1; after.webp is the page after step 2.

## Unsure

None.
