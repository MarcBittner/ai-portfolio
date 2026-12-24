# Claims

- "A retry does not make a second request." | src/core.ts:42 | npm test, 9 passed; live demo step 1: received 2 times, kept once
- "Risk wording moves a request ahead of non-urgent ones." | src/core.ts:5 | npm test: risk language goes to the front
- "The crisis number stays on the phone screen." | mobile/CoachScreen.tsx:77 | live demo: shown while sends failed
- "The event log leaves out message text." | src/core.ts:19 | live demo event log after the walk
- "The phone says it took 2 tries and was saved once." | mobile/CoachScreen.tsx:33 | live demo step 1
- "Tested with Node 20.20." | package.json:6 | npm ci, npm test (9 passed), build and start ran on Node 20.20.2
- "The last command serves on port 8080." | src/server.ts:5 | npm run build, npm start, fetched /health
- "**Limits:** a queue holds 30 requests and the server keeps 500 sessions." | src/core.ts:59 | read the three limits

## Not run

- No Docker image was built.

## Pictures

pending

## Unsure

none
