# Fan drop launch gate

An artist announces a drop. Fans arrive in minutes, many of them signed in, and the app holds their email, city, birth date and shipping address. Two things decide whether the launch goes well: the security rules must not leak that data, and the drop page must survive the first five minutes. This demo checks both before launch and answers go or no-go.

## What it shows

- **Security rules tested like code.** A Firestore-style rules model (collections for fans, pre-saves, orders and drops) runs 20 access tests: who may read, list, create and edit what. Ten must be denied. An allowed read that returns an email, city or birth date to someone else counts as a leak even if the test only asked for "allow".
- **Three pull requests that break the rules.** A fan leaderboard that opens every profile, a pre-save endpoint that accepts anyone, a merch dashboard that shows every order. Each one is blocked with the failing tests named.
- **A model proposes the repair, code grades it.** The model picks fixes from a catalog by id. Code applies them and re-runs all 20 tests, including the ones that must still be allowed. An invented id is rejected, an over-locking fix (deny everything) fails the positive tests, a fix that was not needed is flagged.
- **A launch plan for the traffic spike.** Pick a club-night post, an album pre-save or a surprise livestream. A small simulator takes edge cache time, counter shards and a write queue, and reports origin load, failed pre-saves and delay. The model's plan sits next to the naive plan and the cheapest plan a code search finds.
- **A gate.** GO needs the repaired rules to pass every test and the plan to hold the spike. Fixing only one of the two stays NO-GO.

## Try it (about 3 minutes)

1. Open the page. The first pull request (leaderboard) is already tested: two tests fail, one of them a leak of email, city and birth date to other fans.
2. Press **Propose fixes (model)**. Read the label for which model answered, the chosen fix ids and the re-run table.
3. In step 3 keep the album pre-save drop and press **Ask the model for a launch plan**. Compare the three columns.
4. Read the gate in step 4. If the model's answers were wrong, use the two "code" buttons and watch it turn to GO. Then pick another pull request or spike and see it flip to NO-GO until both are fixed.
5. Open the **Eval** tab for the code-only checks.

The shared model on the free tier is small and often wrong, which is the point: the table shows exactly how (an over-broad fix, a missed fix, a plan that queues too long). Press **Use the code planner instead** and **Use the code tuner instead** to see the gate turn to GO.

If the shared model is busy, offline or out of allowance, the page says so and shows what the code answered instead. The label always names the tier that produced the text.

## Why it is built this way

The model never decides what is safe. Rule behaviour comes from a small evaluator and a fixed test list, capacity comes from arithmetic that anyone can read, and the model only chooses from options that code then verifies. A wrong or confused model answer shows up as a failing test or a red column, never as a silent pass. The positive tests matter as much as the negative ones: "deny everything" is a perfect privacy fix and a broken product.

## Technical details

- TypeScript (strict), Node 20, `node:http`, no runtime dependencies; one static page in plain JavaScript. State is rebuilt on start.
- `rules.ts`: operations `get`, `list`, `create`, `update`, `delete`; principals `anyone`, `signedIn`, `owner`, `admin`; optional field allowlist (read projection or writable fields). `list` under an owner rule needs a query scoped to the caller. Default deny. `piiExposed` flags PII fields (per `SCHEMA`) returned to anyone who is not the owner or an admin.
- `suite.ts`: the 20 tests, each tagged with the catalog fix that repairs it. `fixes.ts`: eight real fixes plus two traps; a fix removes its operations from existing rules and adds the replacement rules, so applying it twice changes nothing.
- `capacity.ts`: burst factor 3, 40% of fans pre-save, 25 edge locations, origin limit 400 req/s, one write/s per counter document (100/s per shard behind a queue with a 5 s flush), 30 s delay limit, cache time up to 60 s, up to 64 shards. These are stated assumptions of the simulator, not measurements of a real platform. `tune` searches 640 plans for the cheapest passing one and returns none when the spike cannot be held.
- `propose.ts`: prompts, tolerant parsing (fix ids by pattern, plan from the first JSON object), clamping with a list of what was changed, and a labelled fallback to the code answer when the model is missing or fails.
- `llm.ts` calls `LLM_GATEWAY_URL` (OpenAI-compatible, `x-visitor-id`, retries on a retryable 429) and returns the gateway's tier and label.
- Endpoints: `GET /health`, `GET /api/state`, `GET /api/eval`, `POST /api/rules/test`, `POST /api/rules/propose`, `POST /api/capacity`, `POST /api/gate`.
- Run: `npm ci && npm run build && npm start` (`PORT`, default 8080). Tests: `npm test`. Eval with exit code: `npm run eval` (21 checks: rules, capacity, gate). Container: `Dockerfile`, 192 MB.
- Limits: a model of security rules, not the Firestore rules language or emulator; the simulator is a first-order estimate. Real use would run the same tests against the real rules file in the emulator in CI.
