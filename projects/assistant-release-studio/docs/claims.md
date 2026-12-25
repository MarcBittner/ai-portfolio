# Claims

- "Rules write the reply." | src/engine.ts:68 | every live step ran without a model call except Reword with model
- "Limit: an accepted rewording replaces the reply in the preview, and it can change the meaning." | web/main.tsx:121 | live: the model turned "unworn items" into "items you're still comfy in" and was accepted
- "A failing question offers a fix." | src/engine.ts:116 | live: two fixes on Trust took the score to 6 of 6
- "Release waits for the tests and a channel." | src/engine.ts:165 | tests: blocked at the start and with no channel; the page button is disabled

## Not run

- Docker image not built. Try it steps were run on the live address with Chromium.

## Pictures

pending

## Unsure

