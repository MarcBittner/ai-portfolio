# Claims

Run locally: `npm ci`, `npm run typecheck`, `npm test` (15 pass), `npm run eval` (6/6, 3/3, 3/3), `npm run build`. Try it was run on the live address with a headless Chromium (click at the canvas centre picked boss).

## Claims checked

- "A request only makes a proposal." | src/app.ts:30 | live page: nothing changed before Apply
- "The limit: your own typing needs no button." | web/main.tsx:61 | read the editor change handler; live page
- "A model's edit is checked before you see it." | src/planner.ts:39 | npm test: a model may not invent numbers, shapes or operations
- "It must name something in the program, and the edited program must still run." | src/planner.ts:50 | npm test
- "A late reply does not replace a newer one." | src/sync.ts:42 | live page: two replies dropped
- "Twelve labelled requests run through the rules planner" | src/evals.ts:6 | npm run eval: 12 cases
- "Two part files with their own undo history" | web/editor.ts:40 | read editor.ts
- "The latest six results: applied, dropped or error" | web/main.tsx:222 | live page
- "Saving: nothing is saved." | web/main.tsx:23 | read main.tsx: sources live in memory

## Not run

- `docker build`: no Docker run here.
- Propose (live model) was not pressed; no model gateway was set.

## Pictures

Pending. A script adds `docs/main.webp` and `docs/after.webp`.

## Unsure

Nothing.
