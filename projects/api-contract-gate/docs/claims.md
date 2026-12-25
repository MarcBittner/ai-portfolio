# Claims

- "Code gives the verdict." | src/gate.ts:16 | ran the three samples with no model configured: BLOCKED, PASS, BLOCKED; /api/check makes no model call
- "A change inside a oneOf block, or a narrower enum on a query parameter, can pass." | src/diff.ts:76 | runGate with endpoint turned into oneOf: PASS; region given enum [us-east]: PASS with 0 changes
- "The model picks from a short list." | src/repair.ts:118 | tests pass a choice outside the list (ignored) and a valid one (applied); no-model run showed "rule (no valid model choice)"
- "one repair run handles the first 12 breaking changes." | src/repair.ts:103 | read; samples have at most 7
- "Compiling is not enough." | src/diff.ts:68 | changed one scope in the base spec: 0 compile errors, verdict BLOCK

## Not run

- Try it step 1 to 5: run against a local `npm start` with Chromium, not a live address, because none answers. The route table was pressed; the TypeScript client is shown by default and the MCP tools button was not pressed.
- The model path was run only with stand-in replies, not a real model.
- `npm ci`, `npm test`, `npm run eval`, `npm run build` were run in a copy of the folder.

## Pictures

pending

## Unsure

- The project has no working live address: scripts/live-urls.json and catalog.json give none, and both usual host patterns answered 404. The README therefore has no live demo line or badge.
