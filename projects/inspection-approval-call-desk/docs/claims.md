# Claims

Run on 24 December 2026 with PHP's own web server and Composer packages, with Chromium for the page and curl for the API. The clock of the server process was set to 18:00 UTC for the daytime steps and left alone for a second run.

- "**An opt-out is checked first.**" | src/Intent.php:20 | "yes but stop calling me" gave opted_out. PHPUnit testStopWinsOverApproval passes. Break attempts: "quit phoning me" was read as unclear, and a call after an opt-out was placed again
- "**A call outside 8:00 to 21:00 customer time is not placed.**" | src/CallEngine.php:22 | ticked the 2 a.m. box: suppressed_quiet_hours and no turns. PHPUnit testQuietHoursSuppressCall passes. With the real clock at 11:59 UTC the default customer was suppressed too
- "Do the first three steps between 15:00 and 04:00 UTC." | src/Inspections.php:12 | 8:00 to 21:00 at seven hours behind UTC is 15:00 to 04:00 UTC. Placed at 18:00, suppressed at 11:59
- "**Replies are read by ordered rules.**" | src/Intent.php:16 | sent the presets and "do not do it", which was read as approve
- "**Each finished call is recorded with its slowest turn.**" | src/CallEngine.php:113 | the Production view count rose after each call. A long question took 1246 ms and was counted as over budget
- "**Known fault:** a call in which the customer approves or declines a repair fails with a server error in this version." | src/Dms.php:14 | POST /api/calls with "Yes, do the brakes.": HTTP 500, no such column: status. On the page nothing new appeared
- "5 of the 9 PHPUnit tests pass." | tests/CallEngineTest.php:61 | PHPUnit: Tests: 9, Errors: 3, Failures: 1
- "One fails because its sample question takes 1196 ms and the test expects more than 1200." | tests/CallEngineTest.php:61 | PHPUnit: Failed asserting that 1196 is greater than 1200

## Not run

- Every step on the live address https://inspection-approval-call-desk-demo.tanglement.ai: the network policy of the session that wrote this refuses the host. The steps were walked in Chromium against the same code running locally. The live app may run another version of the code, so the known fault could not be checked there.
- The two `docker` lines: no Docker daemon in that session. The same code was run with `composer install` and PHP's own web server, as the Dockerfile does.

## Pictures

- `docs/main.webp` and `docs/after.webp` are pending. A script adds them later.

## Unsure

- Nothing left. The write-back, its retry and its protection against repeats are not described as working, because they fail.
