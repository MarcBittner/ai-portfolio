# Claims checked

- "A fact read from a source carries that source." | lib/search.ts:35 | `npm test`; Try it step 2 highlighted the passage
- "A missing fact is shown as not found." | lib/search.ts:40 | `npm test`; Try it step 1, a company ranked last with a not found chip
- "A model only proposes what to look for." | lib/intent.ts:41 | `npm test` proposal tests; no gateway configured locally
- "Doubtful spreadsheet fields wait for a person." | lib/state.ts:53 | `npm test`; Try it step 4: 8 in review, 4 not found, 12 open
- "The summary counts 27 fields filled, 8 in review and 4 not found." | lib/crm.ts:120 | Chromium walk on `npm run build` output
- "A blank field is filled when its confidence is 70% or more; otherwise it goes to the review queue." | lib/crm.ts:104 | `npm test`; upload of partial names gave 0.73 filled and 0.69 review
- "A source more than 400 days old counts for less." | lib/facts.ts:16 | `npm test` confidence test
- "`lib/universe.ts` generates 40 companies in 6 sectors, 40 website pages, 8 investor reports and 60 job postings, the same on each start." | lib/universe.ts:9 | `GET /api/bundle` returned 40, 40, 8, 60
- "You see Fund B's own list of three companies instead of the rows you uploaded." | lib/state.ts:7 | Chromium walk: 3 rows
- "Then open port 3000." | package.json:7 | `npm run dev`; `GET /health` on port 3000 answered ok
- "**A missing fact is shown as not found.** A company whose sources state something different is left out." | lib/search.ts:62 | `npm test`

## Not run
- The Try it steps on a live address: the project has none (its catalog entry has no address and the usual hostnames answer 404). They were run against a local build.
- The model button against a real gateway: none configured.
- The Dockerfile: no Docker daemon.

## Pictures
Pending: a script adds docs/main.webp and docs/after.webp later.

## Unsure
None.
