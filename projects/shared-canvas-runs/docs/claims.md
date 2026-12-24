# Claims and how they were checked

For the reviewer. Lines refer to this project. "Local build" means the production build, started with the commands in the README and driven in Chromium or with direct requests.

## Claims

- "An edit redoes only what depends on it." | src/server/engine.ts:12 | Changed the music in the local build: two steps made, four reused. Store limit read at line 28.
- "A text edit against an old version is refused." | src/shared/ops.ts:38 | Did the teammate step: refused, and the field then held the teammate's text. Removed a step in a second window while the first was typing: it was removed.
- "One failed step does not stop the rest." | src/server/engine.ts:70 | Entered "fail" in the local build: one failed, the final cut skipped, four made for 24 credits.
- "A connection has to fit." | src/shared/graph.ts:25 | Covered by "loops and wrong media types cannot be wired" in test/flow.test.ts, which passed. Not tried by dragging in the browser.
- "Six steps are made for 89 credits." | src/shared/graph.ts:18 | First run in the local build: 6 made, 0 reused, 89 credits.
- "Two steps are made for 20 credits and four are reused, which saves 69." | src/server/engine.ts:55 | Second run in the local build after the music edit.
- "The text of one step, its model when there is a choice, and after a run a short code for the result and what it was built from" | src/web/Inspector.tsx:43 | Ran the flow in the local build and opened four steps. Image shows text, model and codes. Music has no model choice. Final cut has no text field. Brief says "your text" in place of the codes it was built from. None of the four panels has a picture; that is on the step in the canvas.

## Not run

- The Try it steps on the live address: the network of this session refuses that host. The same steps were done on the local build.
- Whether the badge links and the live address answer: refused for the same reason, so the check ran with `--no-net`.
- Connecting two steps by dragging in the browser. The rule behind it is covered by a test.

## Pictures

- `docs/main.webp`: pending. Should show: The canvas after a run, with status and cost for each step.
- `docs/after.webp`: pending. Should show: A refused edit on the brief, with the teammate's text.

## Unsure

- Nothing left in the README that could not be traced to the code or a run.
