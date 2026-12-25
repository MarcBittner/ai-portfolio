# Claims

- "The replay runs the changed code." | src/engine/replay.ts:27 | Replay all changes on the live demo
- "Six of the seven sample changes swap a real function or setting in the engine" | src/engine/gate.ts:57 | read CHANGES: the seventh has patch none
- "Money rules block a change on their own." | src/engine/gate.ts:102 | live demo: liquidation on last trade blocked
- "An unannounced difference in the table is blocked." | src/engine/gate.ts:108 | live demo: fee rounding blocked
- "The risk tier comes from the paths touched." | src/engine/gate.ts:76 | live demo: chart colour change can auto-merge
- "A seeded generator builds 96 resting orders, 60 market orders, 200 positions, 60 price ticks with a three-tick wick on the last trade, and signed orders with some sent twice." | src/engine/scenario.ts:14 | read the generator: 12 levels x 4 x 2 orders, array lengths 60, 200, 60
- "Request bodies are limited to 4,096 characters." | src/server/app.ts:34 | read body()

## Not run

- Run it: `git clone` was not run; a copy of the folder was used.
- Try it: all four steps were done on the live address with a headless browser.

## Pictures

Pending.

## Unsure

Nothing.
