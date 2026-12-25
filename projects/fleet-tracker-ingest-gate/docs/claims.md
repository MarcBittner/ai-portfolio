# Claims

- "The review replays messages, so it can name who breaks." | src/review.ts:25 | app: Make battery_pct required showed 4 of 10 trackers, firmware 3.8, 12 of 30 messages
- "It checks 30 recorded messages against the proposed contract and reports the firmware and tracker count rejected." | src/fleet.ts:36 | recordedCorpus() returned 30 (10 machines, 3 each); app showed the firmware table
- "It also fails a change that drops, retypes or loosens one of seven stored fields." | src/review.ts:4 | counted the STORED entries; npm test case with optional event_id is blocked
- "The limit: the recordings come from the ten machines in the code, and firmware is not one of the seven, so removing it is approved." | src/review.ts:4 | review() of the contract without firmware returned approved
- "A failing reading is retried, then set aside." | src/lib/consumer.ts:53 | app outage: 52 retries, then 13 exhausted to the dead-letter queue
- "It makes five attempts, 500 ms apart." | src/pipeline.ts:10 | dead letters showed 5 attempts; bad data showed 1
- "A resend or a late reading does not move a machine back." | src/store.ts:33 | save(): same id with new position returned duplicate; older reading returned late; latest position unchanged
- "A contract failure is kept out of the reliability figure." | src/pipeline.ts:133 | app: one bad message, figure read 100.0%; during outage 61.8%; after replay 100.0%
- "Retries climb, then 13 events join the queue marked Can replay, and the error budget used goes far past 100%." | src/pipeline.ts:142 | Chromium run: 52 retries, 13 Can replay, 3824% of error budget used

- "Lists up to 25 stored failures, newest first, with attempts, kind and reason" | src/pipeline.ts:129 | read the LIMIT 25; a second reader sent two outages and got 25 of 28 rows

## Not run
- The live address: this session's network does not allow it. The Try it steps were done in Chromium on a local build with a temporary RabbitMQ and PostgreSQL.
- docker build and docker run: not run.

## Pictures
Pending.

## Unsure
None.
