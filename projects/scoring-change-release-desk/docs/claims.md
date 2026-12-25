# Claims

Checked with Node 22: `npm test` (5 of 5 pass), `npm run build` and a Chromium walk of the live address.

- "The checks try each set of ticks on select-all questions." | src/desk.ts:23 | read the code (all 2^n subsets); live: all five ticked was the counterexample
- "The limit: number answers get only six sample strings, and repeated ticks sent through the API are not tried." | src/desk.ts:33 | read the code
- "A failing check blocks approval." | src/desk.ts:106 | test "a failing change cannot be approved and an unapproved one cannot be released"
- "The server runs the checks again and refuses." | src/desk.ts:109 | same test
- "A passing change still needs a written note." | src/desk.ts:114 | live: empty note gave "Write what you checked (at least 20 characters)"
- "The code shown is printed from the loaded functions." | src/desk.ts:176 | read the code (toString)
- "Release goes by class section." | src/desk.ts:4 | live: only Section A showed New after one release
- "The first stage is one section of 30 students, then two, then four." | src/desk.ts:4 | read the code; live table showed 30 per section
- "A second change to the same question type cannot be approved until the first is rolled back." | src/desk.ts:111 | read the code
- "**Data:** 120 generated submissions for four questions." | src/data.ts:20 | read the code: 30 for each of four sections
- "A[120 sample submissions]" | src/data.ts:1 | same

## Not run

- `docker build`: not run, images are not built here.

## Pictures

- pending

## Unsure

- none
