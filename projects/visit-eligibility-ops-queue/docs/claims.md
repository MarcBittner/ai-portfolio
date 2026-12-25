# Claims

- "The model does not decide." | src/queue.ts:75 | live demo: asked the model on C. Haddad, status stayed needs review until a button was pressed
- "A requirement the model reports needs a quote from the note." | src/domain.ts:66 | live demo showed "Rejected by code: priorAuthRequired: quote is not in the payer note"
- "A flagged visit waits for a person." | src/queue.ts:33 | npm test: needs a note to approve, decides once; live demo
- "Approve visit needs a note." | src/queue.ts:101 | read decide(); live demo refused an empty note
- "A timeout, rate limit or outage gets up to four tries, with a wait between them." | src/domain.ts:19 | live demo: D. Lindqvist four tries, waits 1.1, 2.4, 5.0 s
- "A lost worker does not lose the job." | src/queue.ts:34 | npm test: crash recovery and lost lease tests passed
- "Its lease runs out after five seconds and a worker takes it again." | src/queue.ts:7 | read; test uses a 200 ms lease
- "Regression set: twelve short notes written alongside the rules reader." | src/evalset.ts:5 | npm run eval
- "Within an hour of step 1, the message reports ten duplicates ignored." | src/queue.ts:21 | live demo: 0 checks queued, 10 duplicates ignored

- "Busy limit: when the demo holds more than 3000 checks, loading is refused until old ones are removed." | src/server.ts:44 | read; not run

## Not run

- `npm start` was not left running for a browser walk of the local copy; the walk was on the live address.

## Unsure

- none

## Pictures

- pending
