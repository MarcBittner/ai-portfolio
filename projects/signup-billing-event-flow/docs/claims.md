# Claims

Run locally: `npm ci`, `npm run typecheck`, `npm test` (7 pass), and a script calling sim.ts and summary.ts. Try it was run on the live address with a headless Chromium.

## Claims checked

- "The recommendation comes from code." | src/sim.ts:130 | recommend() returns queue
- "The code takes the designs that meet the targets in all three traffic cases and picks the one with the fewest moving parts." | src/sim.ts:131 | dashboard(): queue and workflow pass all three
- "The limit: the figures come from a seeded simulation, not a load test, and the count of parts is set by hand." | src/sim.ts:5 | read sim.ts
- "A model draft is checked before it is shown." | src/summary.ts:22 | live page bad draft rejected with four reasons
- "It is replaced by a summary written by code if it does not contain the letters queue, is under 40 characters, or uses phrases such as recommend the workflow." | src/summary.ts:23 | check() on BAD_DRAFT; npm test
- "The limit: advice against the queue in other wording passes." | src/summary.ts:26 | check() returned no reasons for 'ninety percent' and for 'Do not use the queue. We suggest the workflow engine instead'
- "With protections on, a repeat charges once." | src/flow.ts:105 | live page: every row with protections on ended in one charge or none
- "A repeat of the same Join key writes nothing, and billing sends one key per subscription to the processor." | src/flow.ts:54 | live failures table, Double click on Join
- "The limit: this is one visitor in a simulation. Email is not unique, so a Join with a new key makes a new member." | src/flow.ts:6 | read the schema: no unique constraint on members.email
- "The event is saved with the member." | src/flow.ts:56 | live failures table, Crash after saving
- "With protections on, both are written in one transaction, so in the crash scenario the publisher still finds the event and billing runs." | src/flow.ts:61 | live failures table: protections on, one charge
- "Seven scenarios, each run against a small database, with a step-by-step trace" | src/flow.ts:21 | counted SCENARIOS
- "The seven scenarios side by side" | src/flow.ts:148 | live page table has seven rows
- "Simulation: 120 seconds of traffic, 32 web slots, 40 queue workers and a 5 second client timeout." | src/sim.ts:22 | read constants
- "Model calls: a model draft, kept or rejected, is reused for about ten minutes." | src/server.ts:26 | read modelSummary

## Not run

- `docker build`: no Docker run here.
- A model gateway was not set locally; the live page's model was used.

## Pictures

Pending. A script adds `docs/main.webp` and `docs/after.webp`. The older docs/screenshot.png is not linked.

## Unsure

Nothing.
