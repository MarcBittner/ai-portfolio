# dispatch-ask-ship-loop

A dispatcher drops a vague message in chat: "flatbed jobs just sit there before anyone picks them up, can we fix that?" Turning that into something shippable is most of the work. This demo does the whole loop on synthetic last-mile dispatch data:

1. It finds which scope facts the message leaves out (who owns the problem, which number, what target, what must never happen, by when) and writes the questions to ask.
2. It replays 60 jobs and 9 drivers through two policies, a dispatcher sweeping the board every 12 minutes versus assignment the moment a job is created, and reports the metric the stakeholder named.
3. It writes the weekly "what shipped, what it told us" note. The model may phrase it; any number it invents is rejected and the code-written note is shown instead.
4. It reviews an AI-written NATS consumer before it ships, and says what is wrong with it.

The honest result is part of the demo: auto-assign cuts flatbed p90 time-to-assign from 62 to 20 minutes, the 10-minute target is **not** met, and the note says why (two flatbed drivers share 18 jobs; assignment logic cannot add drivers) and what to ask next.

**Live:** https://dispatch-ask-ship-loop.demo.tanglement.ai

## Try it (about three minutes)

1. Open the page. The first sample ask is loaded. Press **Find the missing scope**: all five facts are missing, and five questions appear, each tagged `model` or `template`. The tier of the shared model that answered is shown; a small CPU model is labelled as such.
2. Press **Fill in the answers from the stakeholder** to see the sample answers (owner, metric, target, constraint, deadline).
3. Press **Run the comparison**. Read the before/after table, the target verdict, and the weekly note. If the model text used a number the code did not compute, the page says it was rejected.
4. Under **Review the AI-written patch**, press **Review it** on the first patch: three rules fire (no idempotency, unbounded query, swallowed error). Switch to *Reviewed version* and review again: nothing fires.
5. Pick *Make dispatch faster* at the top and find the missing scope again: nothing is stated, so nothing is guessed.
6. Open the **Eval** tab for per-class precision and recall and the regression gate.

## Why it is built this way

- **Code decides, the model phrases.** Metrics, the target verdict and the review flags are computed by tested code. The model writes questions and prose, and its prose is checked against the computed numbers.
- **It works with no model.** Without `LLM_GATEWAY_URL` (or with the box unchecked) every step still runs, using question templates and the code-written note.
- **The result is not rigged to win.** The target is missed on purpose, because the data says it would be; the useful output is the next question for ops.
- **Small and replayable.** The simulation is seeded, so the same replay gives the same numbers every time, and the tests pin them.

## Technical details

- TypeScript on Node 20, no runtime dependencies; plain `node:http` server and a static page. `npm test` runs `tsc` then `node --test`; `npm run eval` prints the per-class eval and exits non-zero if any class is below 0.90.
- `src/bus.ts` is an in-process stand-in for NATS subjects with `Nats-Msg-Id`-style dedupe: the replay publishes every `jobs.assigned` twice and counts the drops. The module shapes (subjects `jobs.created`, `jobs.assigned`) match what a NATS consumer would subscribe to; there is no Postgres or Redis here, and the review rules are static text checks, not a SQL or type analysis.
- `src/gaps.ts` detects scope facts with regexes (eval: 8 labelled chat messages). `src/review.ts` has five rules (eval: 6 labelled patches). Both sets are small; treat the 1.00 scores as a regression gate, not a measurement of generalisation.
- `src/sim.ts`: minute-stepped replay, Manhattan distance, service time 15 minutes plus half the deadhead miles, equipment must match, nearest idle driver for auto-assign and lowest id for the manual sweep. Percentiles use nearest rank.
- `src/loop.ts` builds the report and validates model prose with `unknownNumbers`.
- LLM calls go to the shared gateway (`LLM_GATEWAY_URL`, `/v1/chat/completions`) with a visitor id; guided requests are fixed so they hit the gateway cache. `npm run prewarm` prints the request lines appended to `projects/llm-gateway/prewarm.jsonl`.
- Container: `Dockerfile` (multi-stage, non-root, `$PORT`), `GET /health`, 160 MB in `oracle.conf`. State is in memory only.
