# Claims

- "Three of the ten go to the new build and fail." | src/service.ts:276 | live page: 3 failed on the canary
- "It waits for three attempts, then promotes at 99% success or better and rolls back below that." | src/service.ts:293 | live gate: rollback at 0 of 3; npm test gate waits
- "Unpaid payouts given to the bad build are handed to the stable one." | src/service.ts:312 | live: 3 unpaid payouts moved
- "It opens an incident at 14.4 times the error budget of a 99% objective." | src/service.ts:25 | live page: PAGE at 17.65x, quiet at 13.04
- "The payout, its two ledger lines and its outbox row share one database transaction." | src/service.ts:144 | read post
- "A failed delivery is retried after 10 and then 20 seconds of a logical clock." | src/service.ts:197 | read dispatch; npm test outage
- "The third failure parks it as a dead letter" | src/service.ts:28 | npm test outage
- "Its lost payouts figure is a fixed zero, not a measurement." | src/service.ts:394 | read resolve
- "The stand-in gateway records each payout id once, so the duplicate figure cannot show a double payment." | src/service.ts:217 | read callGateway
- "Requests the app handles are answered with a request id" | src/server.ts:129 | npm test http case

## Not run
- Resolve was pressed on the live page; the panel text of the postmortem was trimmed in the capture. The Dockerfile was not built.

## Pictures
pending

## Unsure
none
