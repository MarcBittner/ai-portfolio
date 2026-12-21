# Subscription retention agent lab

![ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)

An agent that finds subscribers likely to cancel, proposes a retention tactic for each cause, tests every proposal against a holdout group, and ships only what is measurably worth its cost. A model writes the customer's message; code checks it before anyone sees it.

## Try it (about 3 minutes)

1. **Who is at risk.** Click "Show the 8 riskiest subscribers". Each risk score lists its reasons (skipped orders, late delivery, no email opens) and the tactic the agent would try.
2. **Let the agent test.** Click "Run the agent". Half of each group gets the tactic, half is held out. You see the lift, a significance score and the net dollars per subscriber. Tactics that do not beat the holdout, or cost more than they keep, are rejected. Set the budget to 0 and run again: nothing ships.
3. **What the subscriber sees.** Pick a subscriber, click "Write the message". A model drafts it; the check blocks any extra offer, number or talk of cancelling. "Try a planted bad draft" shows the block. The page always says whether the model or the fallback text answered.

## Why it is built this way

- The guess and the test are separate. The agent's proposals come from the reasons on file; whether they ship is decided by the experiment, not by the guess.
- The simulated customers react by a hidden table the agent never reads, so a wrong proposal can be rejected for real.
- The model writes words only. Which offer, and which numbers, come from code.

## Technical details

TypeScript on Node 22 (type stripping, no build step, no runtime dependencies), plain HTML/JS front end. `src/data.ts` seeded synthetic subscribers and a transparent risk score; `src/tactics.ts` the tactic catalogue, hidden effects and proposal rules; `src/agent.ts` holdout experiment, two-proportion z test (ship at z >= 1.64), net value after offer cost, test budget; `src/message.ts` gateway call with output check and fallback. Everything is deterministic for a seed. Data is synthetic. Tests: `npm test`, `npm run typecheck`. Container: `GET /health`, `$PORT`, `LLM_GATEWAY_URL` optional.
