# Claims checked

- "The model gives a second opinion and decides nothing." | app/api/spotcheck/route.ts:14 | read the route: the reply is returned and a count logged; on the live address the button returned three answers and the leak check did not change
- "A run that leaks a checked identifier cannot be released." | lib/pipeline.ts:96 | local API: run with cue_name off, then release answered "only a complete run that passed the PII gate can be released"
- "A chunk is added whole or not at all." | lib/pipeline.ts:79 | `npm test` (9 passed); Try it step 2: 7 of 12 chunks, then resume to the same counts
- "The review room refuses a lab reviewer until a release and a grant." | lib/access.ts:17 | local API: read before release 409; lab_reviewer without grant 403; role=analyst without grant 200
- "Editing the detail of an audit entry breaks the chain." | lib/audit.ts:25 | Tamper button showed the break; a probe that rehashed all later entries verified ok
- "Press **1. Ingest 60,000 raw rows**. The run completes in chunks, and the table shows **Stored (clean)**, **Quarantined** and **Duplicates dropped**." | app/workbench.tsx:64 | Chromium walk, local and live: 12 of 12 chunks
- "Press **2. Same, but the worker dies at chunk 7**, then **3. Resume**. **Attempts** lists two tries and **Same as an uninterrupted pass** says yes." | app/workbench.tsx:67 | same walk
- "When `LLM_GATEWAY_URL` is set, a button sends up to three stored notes to a model and, if the calls succeed, shows the first word of each reply." | app/api/spotcheck/route.ts:11 | live walk; `npm test` covers the first-word cut

## Not run
- The Dockerfile: no Docker daemon in this session.
- The model button with a local gateway: run on the live address only.

## Pictures
Pending: a script adds docs/main.webp and docs/after.webp later.

## Unsure
None.
