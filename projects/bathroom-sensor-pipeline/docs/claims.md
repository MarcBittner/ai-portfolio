# Claims

Run on a local copy, Python 3.11 and PostgreSQL 16. pytest with `DATABASE_URL` set: 10 passed.

- "A seat keeps its scan until the cloud confirms it." | src/scanpipe/pipeline.py:119 | pytest, test_offline_site_keeps_scans_then_replays_without_double_counting; app: held 12 during the outage, 0 after it; 12 simulated hours with all three faults on: 137 held, 0 after recovery
- "Sending a scan twice counts it once." | src/scanpipe/pipeline.py:88 | the same signed upload posted twice to /api/intake: "accepted", then "duplicate"
- "Limit: a different scan sent under a used number is ignored too." | src/scanpipe/pipeline.py:91 | another image with a valid signature and a used number: "duplicate"
- "A retry does not create a second care record." | src/scanpipe/pipeline.py:183 | pytest, test_failing_care_record_dead_letters_then_replay_delivers_once; app, step 4: 12 alerts, 12 records; the 12-hour run: 43 alerts, 43 records
- "Bad firmware is rolled back without a person." | src/scanpipe/pipeline.py:248 | pytest, test_bad_firmware_is_rolled_back_and_no_scan_is_lost; app, step 5
- "Limit: the check sees refused uploads only." | src/scanpipe/pipeline.py:251 | read in the code
- "Held on seats goes up to 12, and On-call opens one incident for the whole building." | src/scanpipe/pipeline.py:346 | seen in the app after Reset and step 1
- "The returning link sent uploads twice, and Duplicates ignored shows 15." | src/scanpipe/pipeline.py:113 | seen in the app
- "24 seats in three buildings, with firmware and scans held" | src/scanpipe/pipeline.py:14 | three buildings of 8 rooms; /api/state gives 24 seats
- "Visitors share one simulation, which starts over after four simulated days." | src/scanpipe/api.py:20 | advanced through the API until the clock went back
- "The signature covers the image, not the numbers sent beside it." | src/scanpipe/contracts.py:20 | an upload with changed numbers and a valid image signature was accepted
- "Once acknowledged, it can come back." | src/scanpipe/pipeline.py:124 | the constipation alert was acknowledged through the API and raised again 15 simulated minutes later

## Not run

- The live address: this network refuses it. The Try it steps were done in a browser on a local copy.
- PostgreSQL 15: the version is the one in `Dockerfile`; the local run used 16. No Docker daemon here.
- `infra/main.tf` and `snowflake/load.sql`: read only.

## Pictures

- Pending: `docs/main.webp` (after step 1) and `docs/after.webp` (after step 5).

## Unsure

- Nothing left.
