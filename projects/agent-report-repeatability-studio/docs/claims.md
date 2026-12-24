# Claims

- "Code builds the table first." | src/orchestrator.ts:20 | read orchestrate: aggregate() builds the table before the writer runs
- "Figures are checked against the table." | src/checks.ts:19 | live demo caught $42,950 as not in the table
- "A failing draft is held." | src/orchestrator.ts:52 | live demo run with a rule ended "Held" after three drafts
- "The order of agents is code." | src/orchestrator.ts:16 | read
- "The gate sets a bar." | src/evals.ts:67 | live demo: Ship, 98% of runs publish, bar 90%
- "Stores feedback as one of four rules" | src/checks.ts:3 | live demo select lists four
- "Scores all three goals on 40 seeds" | src/evals.ts:41 | live demo showed 120 runs
- "The first draft fails two checks and the second passes." | src/model.ts:33 | live demo with the default seed
- "Rules are kept under an id the page sends, for up to 500 ids, and a restart clears them." | src/app.ts:9 | read; ids that are too short or malformed share one set

## Not run

- A real model endpoint.
- The Docker image.

## Pictures

pending

## Unsure

none
