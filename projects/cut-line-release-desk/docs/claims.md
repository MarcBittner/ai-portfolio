# Claims

Run on 24 December 2026 with PHP's own web server, the built Vue page and a real PostgreSQL, with Chromium for the page and curl for the API.

- "**There is one cut line.**" | src/Plan.php:24 | PHPUnit testNothingBelowTheCutLineIsCommittedEvenIfItWouldFit passes
- "The team has 48 days instead of 62." | src/Plan.php:19 | set Incident action days to 20: the page read "36 of 48"
- "In step 1 it leaves 12 of 48 days free." | src/Plan.php:27 | the page read "36 of 48 engineering days committed", and 48 minus 36 is 12
- "**An acceptance belongs to the exact text.**" | src/Plan.php:64 | accepted, moved an item up: "The plan changed after ... accepted it. Ask again." Break attempt: toil 14 to 15 with incidents 6 to 5 left the acceptance current, as the README says
- "**The checks run the code that is on the screen.**" | src/Release.php:29 | ran the checks on the proposed rule: 2 of 4 fail. After the correction the page asked for a new run, then 4 passed
- "**The server decides on a go, not the button.**" | src/App.php:139 | posted a go to /api/release/decide without checks and with an empty rollback step: refused both times. One letter in each field was accepted
- "**Delivery numbers come from change records.**" | src/Delivery.php:22 | PHPUnit testDeliveryNumbersComeFromTheRecords passes
- "The app counts them from 39 invented changes over 90 days." | src/Delivery.php:10 | the page showed 26 AI-assisted and 13 hand-written changes, together 39
- "A change waits 36 hours for review, against 8 hours for writing it." | src/Delivery.php:13 | read in section 3 of the page after a reset

## Not run

- Every step on the live address https://cut-line-release-desk-demo.tanglement.dev: the network policy of the session that wrote this refuses the host. The steps were walked in Chromium against the same code running locally.
- The two `docker` lines: no Docker daemon in that session. The same steps as in the Dockerfile were run by hand: the web build, `composer install`, the seed script and PHP's own web server.

## Pictures

- `docs/main.webp` and `docs/after.webp` are pending. A script adds them later.

## Unsure

- Nothing left. Sentences that could not be shown were removed.
