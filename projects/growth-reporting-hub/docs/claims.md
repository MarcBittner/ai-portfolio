# Claims

Run on a local copy (Node 22) with a scripted Chromium. The copy check was tried with a small local stand-in for the model that returned fixed lines.

- "The table now has one row per ad, and the projection below gives a month-end total of $79,625." | src/reports.ts:51, src/reports.ts:83 | Grouped by creative: six rows for the first client. Read the total on the page.
- "Code checks each ad line before it is saved." | src/copy.ts:9, src/copy.ts:10, src/copy.ts:48 | Stand-in lines with "Guaranteed cure" and with 95 characters: refused on the page, and again when sent to `accept`. "Clinically proven to end insomnia" passed. The tag "guaranteed cure" was saved.
- "The page says who wrote the lines." | src/copy.ts:41, src/copy.ts:38 | With no model: "No model answered, so these lines come from fixed templates."
- "Reports stay inside one client." | src/reports.ts:17, src/app.ts:8, src/schema.ts:81, src/schema.ts:82 | Asked for the other client's app in GraphQL and MCP: refused. As the other client, asked for copy for the first client's file and accepted it: both worked. No header means the first client.
- "A dropped upload goes on from the last piece." | src/creative.ts:79, src/creative.ts:84 | Pressed the button: it stopped at about 10 MB, went on, and ended with a checksum over 25165824 bytes. `npm test` sends a piece at the wrong offset: refused.
- "An expired login is not retried." | src/integrations.ts:38, src/integrations.ts:34, src/integrations.ts:35 | The iOS store run shows 1 attempt. The third press on the attribution partner gave 3 attempts and "1s, 2s".

- "**Tests:** 11 tests cover totals, client scope, forecasts, share links, uploads, sync, retries, copy checks and MCP." | tests/core.test.ts:16 | `npm test`: 11 pass.


## Not run

- The live address: this network refuses it, so the steps were done on a local copy.
- `docker build`: no Docker service here. The commands under Run it were run instead.
- A real language model: none is reachable here.

## Pictures

- `docs/main.webp` and `docs/after.webp` are linked and still to be made.

## Unsure

- This folder has no LICENSE file. The badge points to the one at the root of the repository.
- The feed counts change as visitors press Run now, so the press that shows 3 attempts can differ.
