# Claims

"Attack script" below means requests sent to `npm run dev` with a local stub as `LLM_GATEWAY_URL`.

- "The total due today reads $671.91, a premium plus a policy fee, above a table of the rating factors." | lib/quote.ts:102 | live demo, button 1: total $671.91
- "The verdict is REVISE: 115% of capacity is allocated, and the planned points leave too little buffer." | lib/team.ts:71 | live demo, button 7: REVISE, "allocated 115% of capacity", PLAN-01 failed
- "Checks facts about a software change against 27 written rules and gives SHIP, BLOCK or NEEDS-INFO" | lib/readiness.ts:84 | live demo, button 6: 26 pass, 1 fail, 0 missing
- "Code decides the verdict, and the model only explains it." | app/api/readiness/explain/route.ts:16 | attack script: stub replies did not change the verdict
- "Rules run first." | app/api/readiness/explain/route.ts:16 | read the route; verdict computed before the model call
- "The model is asked about failed or missing rules, and a reply that names a code such as OPS-01, set apart from other text and not on that list, is swapped for the template." | lib/narrate.ts:63 | attack script: ROLL-01 and OPS-99 were replaced; "XY-01" and "ops-99" passed, as did "_ZZZ-99_" in the reader's run, hence the limit
- "The price is worked out on the server." | lib/application.ts:85 | attack script: totalDue 1 sent with the application, quote came back 671.91
- "The application is priced again from the quote inputs, so a total sent with the request is ignored." | lib/application.ts:85 | same attack
- "One application binds one policy." | lib/purchase.ts:89 | attack script: same key returned the same policy, a new token request got already_bound, a new key with the used token got csrf_invalid
- "A repeat with the same key returns the same policy, and a bound application is refused a new token." | lib/purchase.ts:78 | same attack
- "A missing fact is not a pass." | lib/readiness.ts:68 | attack script: empty facts gave NEEDS-INFO
- "The limit: with zero open roles, the hiring panel rule passes without its fact." | lib/team.ts:92 | read the branch
- "Privacy: visitors share one memory store, and `/api/policies` returns the bound policies of all of them, with the insured name and a masked email." | app/api/policies/route.ts:9 | attack script: GET /api/policies listed the insured name
- "Money: premiums and payments are rounded to whole cents, and the first of six monthly payments takes the remainder." | lib/purchase.ts:30 | attack script: 112.01 then five of 111.98

## Not run

Nothing left out. The five Try it steps were run on the live demo, and `npm ci`, `npm test` and `npm run dev` were run in a copy of the folder.

## Pictures

Pending: `main.webp` and `after.webp` are added later by a script.

## Unsure

Nothing.
