# Claims

- "Checks run before routing." | src/router.ts:57 | local run: card and injection samples blocked with no attempts
- "A blocked prompt reaches no model." | src/router.ts:57 | local run showed attempts [] for blocked prompts
- "Ranking is plain arithmetic." | src/models.ts:58 | read scoreModel and rank; npm test passes 7 of 7
- "A failed call is not the end." | src/router.ts:77 | local run: three failed attempts then offline template; break top gave injected failure
- "Spend is capped." | src/router.ts:88 | read; UI showed upstream calls 5/300
- "By default the service allows 300 model attempts, and 20 per caller name." | src/router.ts:88 | read; UPSTREAM_BUDGET default in src/server.ts
- "All 8 cases pass." | src/evaluate.ts:13 | local run with LLM_GATEWAY_URL=http://localhost:9: 8 / 8 passed
- "`/api/metrics` shows recent results to anyone who can reach the server, including answer text." | src/metrics.ts:1 | read snapshot(): recent holds full results

## Not run

- A real model gateway and Bedrock: none here.
- The live demo: taken down (scripts/not-live-demos.txt).

## Pictures

pending, to be taken from a local run

## Unsure

none
