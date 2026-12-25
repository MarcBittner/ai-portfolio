# Claims behind the README

- "Code picks the problem to fix first." | src/ClassBooking.Api/Delivery.cs:56 | ran the app, GET /api/teams: reservations failure_rate 0.6 before restore 0.58, payments lead_time 1.71 first
- "Each measure is compared with a fixed limit, and the misses are sorted by how far past the limit they are, as a share of the limit." | src/ClassBooking.Api/Delivery.cs:53 | same call, order matched the ratios
- "A draft must name the same first problem." | src/ClassBooking.Api/Coach.cs:32 | mock model service returned focus restore for reservations: template came back
- "Digits in a model draft are compared with the team's data." | src/ClassBooking.Api/Coach.cs:38 | mock returned 63 percent: template came back. Mock returned "ninety percent" and "95 percent" (restore value): both accepted
- "The page says who wrote the draft." | src/ClassBooking.Api/Coach.cs:89 | mock returned HTTP 500 and the template came back with its reason; mock returned an empty choices list and the request answered HTTP 500
- "Each reservation takes SQLite's write lock before it counts the taken seats, and the idempotency key column is unique." | src/ClassBooking.Api/Booking.cs:61 | dotnet test, 13 passed, includes a 40 request rush run five times
- "A key repeated for the same member returns the stored reservation with its current status." | src/ClassBooking.Api/Booking.cs:69 | read the lookup; POST retry-protected showed the same reservation replayed
- "Compares four teams with seven standards and names what to fix first, if anything" | src/ClassBooking.Api/Delivery.cs:34 | GET /api/teams returned four teams; Standards has seven entries
- "Press **Retry with an idempotency key**. The same four requests leave Ana holding one seat, and the log marks the repeats as replayed." | src/ClassBooking.Api/Scenarios.cs:21 | pressed on the live address
- "A member on a bad connection must not end up holding the same spot four times, and each engineering team needs a few delivery measures that can be discussed calmly." | src/ClassBooking.Api/Scenarios.cs:21 | read the retry loop

## Not run

- Docker build: not printed in the README.
- No Try it step was skipped. The five steps were run on the live address with a local Chromium; the model draft there came from a fallback model tier and said the review wait exceeds the standard "by three minutes", although the data is in hours.

## Pictures

Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure

Nothing.
