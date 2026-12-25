# Claims

- "Publishing runs the checks on the server." | src/app.ts:24 | curl: a $24 page and a "Cures insomnia" headline were refused with 409
- "The limit: **Make live** restores a stored version, even a rolled back one, without checking it again." | src/app.ts:105 | Chromium: pressed Make live on rolled back version 2 and it became Live
- "A page is judged on margin per visitor." | src/sim.ts:35 | Chromium: version 2 rolled back on -1.8%, version 3 live on +0.9%
- "The new version takes over only if that figure is at least as high as the live one, whatever conversion does." | src/sim.ts:35 | read canary(); npm test rollback case
- "The model writes the copy and sets no price." | src/agent.ts:6 | stub endpoint: a reply with an extra price key was rejected as not matching the schema
- "The limit: the word list is short, so \"Reverses diabetes\" passes, and typed terms are not scanned." | src/gates.ts:6 | curl: headline "Reverses diabetes for good" and terms "Cures insomnia. No subscription." were published
- "The publish box covers the built-in agent and the MCP tool." | src/mcp.ts:42 | npm test MCP case; read /api/agent
- "The limit: the HTTP publish endpoint does not check the box." | src/app.ts:97 | curl: POST /api/publish with by Agent published with the box unticked
- "A repeat of a later order is not replayed." | src/db.ts:76 | read order()
- "The server keeps 500 workspaces and stores the first 200 orders in each." | src/db.ts:5 | read
- "16 tests cover the checks, the rendered page, the agent loop, rollback, order replay, workspace separation and the MCP publish rule." | tests/release.test.ts:14 | npm test: 16 passed
- "The price becomes $24, two checks fail and Publish to test traffic is greyed out." | src/agent.ts:100 | Chromium: price 24, margin and price step failed, button disabled
- "The price becomes $31 and all six checks pass." | src/agent.ts:90 | Chromium: price 31, six Pass

## Not run

- The live address: this session's network does not allow it. The Try it steps were done in Chromium on a local build.
- A real model: only a local stand-in endpoint was used.

## Pictures

Pending.

## Unsure

None.
