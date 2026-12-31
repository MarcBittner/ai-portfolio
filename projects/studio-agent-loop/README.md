# Studio agent loop

A studio board for three client projects. Press a ticket and a recorded agent change goes through guardrails and
evals, then ends in a pull request or a stop with its reason. All clients, tickets, hours and prices are invented.
No model runs: the attempts are recorded TypeScript functions, and the page executes them against each ticket's cases.

**Live demo: [studio-agent-loop.demo.tanglement.ai](https://studio-agent-loop.demo.tanglement.ai)**

## Try it

1. Press **Run the first ticket**. Attempt 1 fails two evals, goes back to the agent, and attempt 2 opens a pull request.
2. Approve it, or send it back with a reason.
3. Press **Seat labels like C12**: stopped, because the change removes a test.
4. Under **Can we trust these evals?** run the bad changes: 11 of 12 are caught. Add the case shown: 12 of 12.
5. Under **Estimate against cost** change the assumed prices.

Raise the cost limit to 3 and run **Find seats together for a group** again: the second attempt is now allowed and passes.

## What decides

| Part | Where |
|---|---|
| Loop, evals, guardrails (size, migrations and secrets, removed or weakened tests, cost) | `web/lib/engine.ts` |
| Known bad changes and the case check | `web/lib/trust.ts` |
| Estimate against cost | `web/lib/money.ts` |
| Recorded attempts | `web/lib/attempts/` |

The guardrail for tests counts `test(` calls, exact assertions and skips. It is a text check, not a proof that a test still tests the same thing.

## Build and serve

TypeScript, React and Next.js with `output: 'export'`. A static export needs no Node server: the built files are
committed in `app/static` and a few lines of FastAPI (`app/main.py`) serve them with `/health`.

    npm ci && npm test && npm run typecheck && npm run build
    uvicorn app.main:app --port 8080

CI rebuilds the export and fails when the committed files differ.
