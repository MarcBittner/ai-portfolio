# team-agent-leverage-review-ts

![screenshot](docs/screenshot.png)

A weekly review for an engineering lead whose location-intelligence team ships with coding agents. For each of seven engineers it answers three questions with numbers instead of impressions: does the agent really save them time once follow-up rework is counted, does their own estimate hold up, and what should the next 1:1 cover. A language model can word the 1:1 brief, but code checks every number and pull-request id in it before you see it.

This is the TypeScript variant: the measurement, the brief validator, the model client and the eval are Node/TypeScript, and the page is a Vue 3 app. The Python original is `team-agent-leverage-review`.

**Live:** https://team-agent-leverage-review-ts.demo.tanglement.ai (synthetic team: 7 engineers, 12 weeks, about 390 pull requests on trade-area, site-score, geocoding and map-tile work).

## Try it (about three minutes)

1. The **Team** page opens on a table of what each engineer says they save against what the data shows. Dana says 40% and measures -8%, flagged as "claim not supported". Two engineers have too few pull requests in one group and get no verdict at all.
2. Click **Dana**. A dot plot shows every pull request by week, assisted or plain, with follow-up fix time in red. The 1:1 brief underneath is written by code and cites real pull requests.
3. Press **Try to break the checks**. Five replies a model could give run through the same validator: a faithful one is accepted; one citing another engineer's PR, one inventing "52%", one obeying the instruction hidden in a PR title, and one citing a PR that does not exist are all rejected, each with the reason.
4. Press **Write with the model**. The shared free model rewords the brief; the page names the model and tier that answered. If its wording fails the checks, or the gateway is busy, you get the code-written brief and the reason.
5. Pick **Marcus**: pull requests merge 33% faster, but 44% need a follow-up fix against 13% of plain ones, so the net saving (28%, interval -9 to 42) cannot be told apart from zero. Pick **Wen**: real saving, but tests are added on 9% of assisted pull requests against 81% of plain ones.
6. Open **Eval**: the generator plants a known effect per engineer, the measurement never sees it, and per-class accuracy is reported over 10 random teams.

## Why it is built this way

- **Honest about what is saved.** Time to merge plus follow-up fix time, compared as medians with a bootstrap interval. A faster merge that causes rework is shown as such, next to the tests that were or were not added.
- **Abstains.** Fewer than six pull requests in either group means no verdict.
- **Code decides, the model words.** Findings and numbers are computed. A model reply is accepted only if every PR id is the engineer's own and part of the evidence, every number was computed, and no saving is claimed when the data shows none.
- **Untrusted text stays untrusted.** PR titles go to the model labelled as such; one carries an injected instruction, and the checks catch what it would cause.
- **Measured, not asserted.** The eval can fail: planted effects are large enough to detect at about 60 pull requests per engineer, and smaller ones come back as "no clear change".
- **Free-tier honest.** Works with no model; runs in 256 MB with no database.

## Run locally

```
npm ci
npm test
npm run build && LLM_GATEWAY_URL=<gateway> npm start
```

## Technical details

- Node 22, TypeScript (strict, no web framework: `node:http`), Vue 3 + Vite front end built into `public/`. `GET /health`, `$PORT`, non-root multi-stage Dockerfile, `oracle.conf` for the host.
- `src/data.ts` seeded generator (planted effect, rework and test-dropping per engineer; own PRNG so every seed reproduces); `src/measure.ts` median ratio with a 600-resample bootstrap seeded from the engineer id; `src/brief.ts` rules brief and validator; `src/llm.ts` shared-gateway client (`x_tier` offline answers are treated as unavailable; the gateway is injected so tests need no network); `src/evalrun.ts` per-class gate and adversarial replies; `src/app.ts` routes as a pure function; `src/server.ts` HTTP and static files.
- Verdicts: SAVES (adjusted interval below 1), REWORK_OFFSET (raw interval below 1, adjusted not), NO_CHANGE, TOO_LITTLE.
- Endpoints: `/api/team`, `/api/engineer/{id}`, `POST /api/engineer/{id}/brief`, `/api/engineer/{id}/attacks`, `/api/eval`.
- Tests: `node --test` over 29 cases (planted effects found, abstention, validator rejections, gateway failure paths, eval gate).
- A 10-team eval run: SAVES 29/30, REWORK_OFFSET 7/10, NO_CHANGE 8/10, TOO_LITTLE 20/20. Every wrong call is listed on the Eval page.
