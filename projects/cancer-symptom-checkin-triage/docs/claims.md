# Claims checked

- "Triage is a short function, not a model." | src/server/triage.ts:28 | `npm test` (12 passed); Try it step 2 gave a red card naming the temperature
- "Opening a record as staff is checked on the server." | src/server/service.ts:74 | `npm test` access test; Try it step 4 refused and logged
- "A handover note is written without a name, symptom or reading." | src/server/service.ts:107 | `npm test` handover test; Try it step 5
- "Sharing is applied to the caregiver answer on the server." | src/server/service.ts:136 | `npm test` caregiver test; Try it step 3
- "A temperature that rounds to 38.0 C or more, a severe symptom or moderate breathlessness makes a check-in red, and the card names the reason." | src/server/triage.ts:31 | `npm test` threshold tests
- "Under **Working as** choose **Engineer in US hours** and press **Write handover note**." | src/web/Access.tsx:72 | Chromium walk, local and live
- "It needs a MySQL database you can wipe: starting the app empties its tables." | src/server/index.ts:26 | `npm start` against MySQL 8.0; without allowPublicKeyRetrieval the TCP connection was refused, with it /health answered 200
- "Set **Temperature (C)** to 38.2 and press **Send check-in**." | src/web/PatientApp.tsx:80 | Chromium walk, local and live: red card

## Not run
- The Dockerfile and MySQL 8.4: no Docker daemon. The app and its tests were run against MySQL 8.0.

## Pictures
Pending: a script adds docs/main.webp and docs/after.webp later.

## Unsure
None.
