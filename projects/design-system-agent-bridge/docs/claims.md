# Claims

Runs were made on a local copy: `npm ci`, `npm test`, `npm start`. A Chromium browser did the page steps, `curl` the rest.

- "**An unknown component is reported, not made up.**" | src/figma.ts:70 | **Checkout (drifted)** uses a Stepper: the code holds `{/* unmapped: Promo */}` and the finding says to build it or pick one.
- "**Old parts are replaced by their successor.**" | src/figma.ts:76 | The old button with `big` became `<Button theme="primary" size="large">`. Attempt to break it: the old button with `disabled` came back without it and without a finding, which is the stated limit.
- "**A wrong value is left out of the code.**" | src/figma.ts:92 | Cancel became `<Button size="small">` with the finding "Fix: secondary".
- "**Colours are compared with the named ones.**" | src/figma.ts:61, src/figma.ts:34 | `#0a9fd8` gave color.brand.500 at distance 10. A component sent with fill `#123456` gave no colour finding, which is the stated limit.
- "**Agents and people read one source.**" | src/registry.ts:34, src/mcp.ts:1, src/server.ts:3 | The page, `POST /mcp` and `/llms.txt` returned the same seven components; all three import `COMPONENTS`.
- "On **1 · Readable by agents**, read the score, 93%." | src/registry.ts:140 | Page run: 93%, with gaps for Modal and Tooltip.
- "You see the page as React code, "2 components mapped", and 5 findings with a fix where there is one." | src/figma.ts:107 | Page run: 2 mapped, 5 findings; the unknown component has no fix.
- "It maps 4 components with 0 findings." | src/samples.ts:7 | Page run: 4 mapped, 0 findings.
- "**Tests:** eight tests cover the score, both sample designs, name matching, the MCP answers, the text index and the ranking." | tests/core.test.ts:9 | `npm test`: 8 tests, 8 pass.

## Not run

- The live address: the network here refuses it. The five Try it steps were done on the local copy instead, and each gave the result described.
- A real MCP client: only JSON-RPC calls with `curl` and from the page.

## Pictures

Pending: `main.webp` and `after.webp`.

## Unsure

None.
