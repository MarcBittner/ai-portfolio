# Claims

- "Edits are data, checked against a parts list." | web/core/ops.ts:17 | Chromium: red and green tones, a carousel and a heading with angle brackets were blocked
- "Eight part types have set properties, values and nesting, and a page is capped at 40 parts, counting its outer container." | web/core/validate.ts:4 | read REGISTRY and validateSize; npm test
- "Publish stays off while the audit has findings." | web/App.tsx:73 | Chromium: Publish disabled with one and two findings, enabled after both fixes
- "One set of typed components draws the page." | web/Renderer.tsx:5 | read LIBRARY
- "Product data is kept apart from the page." | web/api.ts:29 | Chromium: add table, undo, add again: 1 fetch, 1 served from cache
- "The limit: after that, a new table fetches them again." | web/api.ts:29 | read staleTime; not waited out
- "A box and six suggestions, a log of applied, blocked and skipped steps, undo and reset" | web/App.tsx:9 | Chromium: six chips
- "Data: the server makes 40 invented products and waits 350 milliseconds before answering." | src/main.ts:36 | read products(); Chromium: last fetch 357 ms
- "A table shows the first eight." | web/components/ui.tsx:82 | read DataTable
- "In windowed mode about 14 rows are in the page at the top of the list." | web/core/window.ts:2 | Chromium: 14 row elements

## Not run

- The live address: this session's network does not allow it. The Try it steps were done in Chromium on a local build.
- docker build: not run.

## Pictures

Pending.

## Unsure

None.
