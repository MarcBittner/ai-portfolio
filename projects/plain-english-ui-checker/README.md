# plain-english-ui-checker

![TypeScript](https://img.shields.io/badge/TypeScript-strict-3178C6?logo=typescript&logoColor=white)
![Playwright](https://img.shields.io/badge/browser-Playwright-2EAD33?logo=playwright&logoColor=white)

Write what should work in plain English. An agent opens the page in a real headless browser, does it the way a user would, checks the result, and keeps the plan so the next run is fast. When the page changes and the plan breaks, it repairs the plan and tells you what it changed.

**Live:** https://plain-english-ui-checker.demo.tanglement.ai (always on, no cold start).

## Try this (about 3 minutes)

The page opens on a goal for a small bundled shop: *"Add the Blue Mug to the cart, open the cart, and check that the total is $12.00"*.

1. **Run it on the original page.** The agent reads the page, picks each control, acts, and screenshots every step. The result shows how many page reads and decisions it needed.
2. **Run it again.** The plan comes from the cache: no page reads, no decisions, same result.
3. **Labels renamed** ("Cart" is now "Basket", "Add to cart" is now "Buy"). The cached plan breaks, the agent finds the renamed controls and records each repair.
4. **Controls moved into a menu.** The cached plan cannot find the cart, so the agent opens the menu and rebuilds the rest of the plan.
5. Click **Pause (take over)** during any run: the agent stops between steps until you resume or step it.
6. Open **Plan cache** to see the stored plan and repairs, and **Eval** to run 3 goals on 4 versions of the page.

## Why it is built this way

- **The model never decides pass or fail.** Assertions are plain text checks in code. A wrong expectation fails, and the eval proves it does.
- **The cache is the point.** Reading the page and deciding what to click is the slow, costly part. A plan that has worked once is replayed with none of it.
- **Repairs are tiered and logged.** Same control with a changed selector, then the renamed control, then a rebuilt plan. Each repair names what changed.
- **Honest about who decided.** The default picks controls with offline rules. If you switch to the shared LLM gateway, the page says which tier answered, and a model answer that does not match a real element is rejected.
- **It can only visit the bundled shop.** Every other address is blocked.

## Run it

```bash
cd projects/plain-english-ui-checker
npm ci
npx playwright install chromium
npm run build && npm start     # http://127.0.0.1:8080
npm test                       # unit + browser tests
npm run eval                   # prints and writes eval-report.md; exits 1 if the gate fails
```

Container: `docker build -t ui-checker . && docker run -p 8080:8080 --memory 512m ui-checker`.

## Technical details

- **Stack:** TypeScript (strict), Node 20, `node:http`, Playwright with headless Chromium. No database; the plan cache is a JSON file under `DATA_DIR` (default `/tmp`).
- **Agent loop** (`src/agent.ts`): per step, snapshot the visible controls (role, accessible name, owning card heading, test id), ground the step to one control, act, verify. Ambiguous matches fail instead of guessing.
- **Step grammar** (`src/rules.ts`): add X to the cart, open/click Y, type "v" into Z, search for "v", submit the form, check that ... Quoted text is protected from splitting.
- **Grounding** (`src/match.ts`): token overlap after alias folding (cart/basket, sign in/log in, search/find, add/buy, email/e-mail), item context scoping, a collapsed menu toggle as a fallback.
- **Plan cache** (`src/cache.ts`): per goal, the parsed steps plus a locator for each (role, name, context, stable selector). Replay checks that a cached selector still points at a control with the recorded name before using it.
- **Healing tiers:** `locator-drift` (same role/name/context, new selector), `renamed` (re-grounded by intent), `replanned` (plan rebuilt from the failing step). A healed plan replaces the cache entry; the repair history is kept.
- **LLM option** (`src/llm.ts`): one OpenAI-compatible call per decision to `LLM_GATEWAY_URL`, asking for `{"ref": n}`. The answer is accepted only if `n` is a visible control of the right kind; otherwise the rules grounder answers and the page says so.
- **Controls:** pause, step, resume and stop act between steps (`gate()` in `src/agent.ts`).
- **Eval** (`src/eval.ts`): 3 goals x 4 page versions x 3 arms (cold plan, cache without healing, cache with healing) plus 4 wrong-expectation controls. Gate: cold and healed arms pass everywhere, plain replay passes on the unchanged page with zero reads and decisions, healing beats plain replay, every control fails. Latest numbers: [eval-report.md](eval-report.md).
- **Isolation:** each run uses its own browser context; requests outside `127.0.0.1/target` are aborted. Runs are queued one at a time so memory stays under 512 MB.
- **API:** `GET /health`, `POST /api/run`, `GET /api/runs/:id`, `POST /api/runs/:id/{pause,step,resume,stop}`, `GET /api/runs/:id/shot/:n`, `GET /api/cache`, `POST /api/cache/reset`, `POST /api/eval/run`, `GET /api/eval`.
- **Environment:** `PORT` (8080), `DATA_DIR`, `CACHE_FILE`, `LLM_GATEWAY_URL` (optional), `CHROMIUM_PATH` (optional).

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).
