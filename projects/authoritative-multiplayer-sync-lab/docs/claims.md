# Claims in the README and what was run

The live address was out of reach of the network used here, so "local" means the app built from this folder and driven in Chromium.

- "The server decides where players are. With validation on, an input faster than the rules allow is refused and that player stands still. The limit: it checks the size of a move, and other kinds of cheating are not modelled." | src/world.ts:32 | local: 118 inputs rejected and 0 cells travelled with validation, 47 cells without. 60 other seeds of the same preset: 0 cells in each
- "The player's guess ends where the server says. The client moves at once, then replays its unconfirmed inputs on top of each server update. The limit: when the connection is still down or very bad at the end of a run, the two positions differ and the page says so. During a run the player can see small jumps." | src/sync.ts:104 | local: "Predicted position converges to server: yes" in each preset. 180 runs over the API, 60 seeds at three network settings: converged in each. Corrections up to 1 cell in the cross-ocean preset
- "Decoded updates match the server. Once the client has confirmed an update, later ones hold only what changed since then, and each decoded update is compared by checksum. The limit: positions are rounded to 1/256 of a cell, and lost updates are skipped." | src/sync.ts:99 | local: 0 mismatches in each preset and in 300 runs over the API. Rounding is Q = 256 in src/world.ts
- "A short drop keeps the session. Within the grace window the client gets the changes since its last confirmed update, or a full update when that one is more than 128 ticks old. After it, the player starts again at the spawn point. The limit: one player drops at a time, and sessions are not stored." | src/sync.ts:124 | local: "recovered, same epoch", then "expired, new epoch (1)". 60 seeds each: recovered in 60 and expired in 60
- "A room moves with its state, or the page says it cannot. Emptying a server packs each room's state, unpacks it and compares the two. The limit: room states are generated for this check, not taken from a running match." | src/fleet.ts:57 | local: two rooms moved, "state checksum matches"; the over-capacity scenario says "no capacity". roomState() makes the state
- "The server rejects more than 100 inputs, and Other client travelled stays at 0 cells." | src/sync.ts:143 | local: 118 rejected, 0 cells
- "The same hacker now travels 47 cells." | src/sync.ts:183 | local: 47 cells
- "Checked wider: 180 extra runs with 60 seeds, up to 600 ms delay and 30% loss, gave no checksum mismatch, and the player's position matched the server at the end of each." | src/sync.ts:191 | POST /api/sync for seeds 1 to 60 with latency/jitter/loss 600/200/30, 80/20/2 and 180/200/15: desyncs 0, converged in 180 of 180
- "Bytes saved: in the cross-ocean preset, sending changes used 48.5% fewer bytes than sending full updates." | src/sync.ts:186 | local: 63,488 full and 32,684 delta, 48.5% saved
- "`node:test`, 10 tests" | tests/core.test.ts:10 | npm test: tests 10, pass 10
- "World step, 20 times a second" | src/sync.ts:18 | read: tickHz 20 by default

## Not run

- The live address. The five steps were walked locally.
- The Dockerfile: no Docker daemon here.

## Pictures

- `docs/main.webp` and `docs/after.webp`: taken from the live page on 2026-12-24.

## Unsure

- No sentence is left open.
