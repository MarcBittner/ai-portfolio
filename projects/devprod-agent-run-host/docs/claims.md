# Claims

Run locally with Node 24: `npm ci`, `npm run typecheck`, `npm run eval` (PASS), `npm test` (11 of 12 pass; the memory test timed out on this machine, and the same worker was killed for memory after about 10 seconds when given 60). Try it was run on the live address with a headless Chromium.

## Claims checked

- "The model's pick is a request." | src/platform.ts:94 | read run(): every action goes through gate()
- "The platform checks a token budget, that the tool is known and on the team's list, the host of a page fetch, and whether a person must approve." | src/policy.ts:50 | live page samples; npm run eval
- "The limit: the host list covers page fetches only, the payments team's email to any address needs just one click, and there is no login, so the caller chooses the team." | src/server.ts:52 | ran an email to a@evil.example: needs_approval
- "The memory limit is real." | src/sandbox.ts:28 | live page: OOMKilled at the 48 MB limit
- "Four sample tasks or your own, with the verdict, the planner that answered and a token count" | public/index.html:30 | live page

## Not run

- `docker build`: no Docker run here.
- A model gateway was not set locally.

## Pictures

Pending. A script adds `docs/main.webp` and `docs/after.webp`.

## Unsure

Nothing.
