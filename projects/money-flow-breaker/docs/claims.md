# What the README says, where it is in the code, and what shows it

- "Try every pair" | apps/web/components/Breaker.tsx:402 | npx vitest run every-pair: 142 single breaks and 8,395 pairs of the safe version, none goes wrong; with CI set, a quarter of the pairs
- "The first run records each outside call, commit, message and click." | packages/breaker/src/engine.ts:210 | npx vitest run breaker -t "one more step in the flow gives more cases"
- "The worker's code stops, its connection closes, and PostgreSQL rolls back." | packages/flows/src/db.ts:34 packages/breaker/src/engine.ts:88 | npx vitest run breaker -t "a break ends the worker"
- "Each run compares them with our records and with what the student read." | packages/breaker/src/engine.ts:458 packages/breaker/src/engine.ts:232 | npx vitest run named-cases
- "Its late write has an old version number." | packages/flows/src/flow.ts:204 | npx vitest run safeguards -t "a slow worker"
- "When two breaks fail together, each is taken out in turn to find the smaller case." | packages/breaker/src/explore.ts:154 | npx vitest run breaker -t "a pair is reported as one break"
- "**Reset sample data** removes only your runs, and runs are deleted after an hour." | apps/api/src/database.ts:38 apps/api/src/database.ts:32 | npx vitest run api -t "two visitors at once"; the hour is KEEP_MS in the same file
- "A run that nobody watches stops after 20 seconds." | apps/api/src/tasks.ts:11 | npx vitest run api -t "nobody watches"
