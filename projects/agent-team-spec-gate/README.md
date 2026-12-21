# agent-team-spec-gate

A team that gets its leverage from AI agents needs tickets an agent can execute, a check on what the agents hand back, and
experiment code you can trust. This demo runs all three on a fictional subscription storefront.

Live: https://agent-team-spec-gate-demo.tanglement.ai

## Try it (about 3 minutes)

1. **Check the ticket.** Pick "Make checkout fast and user-friendly" and press Check the ticket. It has no contract errors,
   no criteria a machine can test and vague words, so it is refused before any agent starts.
2. **Send a good ticket to the team.** Pick "Subscription checkout endpoint" and press Send it to the agent team. Round 1: both
   agents claim every criterion passes. The verifier replays each criterion and finds a float price, a leaked field, a 400 where
   the ticket says 409. Round 2: fixed and merged.
3. **See an agent escalated.** Pick "Experiment assignment endpoint". One agent keeps a defect (an unknown experiment returns 200,
   the ticket says 404) and is held for a human instead of merged.
4. **Run the storefront experiment.** Press Run the experiment: traffic split check first, then the conversion difference, with the
   number of visitors the lift needs. Lower Visitors to 2000 and the verdict changes to "keep running".

## Why it is built this way

- **Code checks the agents.** An agent's claim of "done" is never the evidence. The verifier runs the criteria and the contract.
- **The ticket is the interface.** A ticket with no declared errors, an unchecked criterion or a word like "seamless" is refused.
- **A broken split voids the result.** The read-out checks the traffic split before it reads conversions.
- The agents are scripted so the run is the same every time. Nothing here calls a model.

## Technical details

Node 22, TypeScript, one process, no framework. `src/ticket.ts` (contract, criteria, lint), `src/handlers.ts` (reference
handlers with injectable defects), `src/verify.ts` (replay and contract shape check), `src/pipeline.ts` (rounds, escalation),
`src/ab.ts` (SHA-256 bucket assignment, chi-square split check, two-proportion z-test). `npm test` runs `tests/gate.test.ts`.
