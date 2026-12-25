# Claims checked for README.md

- "Edits arrive as data, and a component registry checks them." | web/core/ops.ts:14 | Make the button #ff00ff, the carousel prompt and a heading titled "rgb(0,0,0)" were each rejected in the step log
- "The registry refuses unknown components, bad nesting, values outside the design tokens and a page over 40 components." | web/core/validate.ts:41 | npm run test:unit registry cases passed; carousel and raw colour tried in the app
- "A rollback restores a saved tree without this check." | web/store.ts:142 | Roll back to v1 brought back the retired tone, flagged by the gate
- "Publish stays disabled while the gate has a finding." | web/GateScreen.tsx:71 | Publish was disabled with two findings, enabled after both fixes
- "The button and the publish action both run the same audit of accessibility, token drift, list length, script size and first render." | web/store.ts:126 | read with GateScreen.tsx:28; app tests passed
- "A measurement that has not arrived does not count against you." | web/core/audit.ts:120 | blocked /api/budget: size showed "pending" and no finding appeared
- "The preview runs in a frame that allows scripts only." | web/Preview.tsx:68 | from inside the frame, reading the parent document raised SecurityError and window.origin was null
- "It has its own opaque origin, both sides check the message shape, and the frame checks the tree again before drawing." | web/preview/dom.ts:176 | npm run test:unit bridge and preview cases passed
- "A rollback puts the saved tree back in the editor." | web/store.ts:139 | Roll back to v1 showed "Rolled back to v1: the editor holds that saved tree again"
- "The gallery is always windowed." | web/AppsScreen.tsx:25 | gallery showed 5,000 apps with 12 rows in the DOM
- "Tests: 35 unit and component tests, plus 4 browser tests in `e2e/publish-gate.spec.ts`." | e2e/publish-gate.spec.ts:4 | npm run test:unit: 35 passed; playwright on a scratch copy: 4 passed

## Not run

- `npm test` as one command, and the browser tests as committed: they were run on a scratch copy with the installed Chromium path and the IPv6 host setting removed.
- The Try it steps on a live address: the demo is not running, so they were run locally on another port.

## Pictures

Pending: a script adds docs/main.webp and docs/after.webp.

## Unsure

Nothing kept that was not run or read in code.
