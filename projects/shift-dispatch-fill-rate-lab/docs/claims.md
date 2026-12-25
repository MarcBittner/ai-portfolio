# Claims checked

- "Offers go out in small waves." | src/sim.js:88 | live step 1: 72.3% against 64.2%, offers per covered shift 5.30 against 9.34
- "Each offer adds to a worker's fatigue in the model." | src/sim.js:60 | npm test "recent offers lower a worker's chance of accepting"
- "The server rejects a change that fails review." | src/app.js:43 | live step 4: rejected with the two failed checks
- "Both methods face the same market." | src/sim.js:17 | read draw(); npm test "same seed gives the same market and the same result"
- "The fill rate is 72.3%, against 64.2% for offering each shift to the six nearest free workers with the skill at once." | src/sim.js:65 | live step 1
- "8 fixed seeds, 1 to 8" | src/sim.js:125 | read sweepSeeds

## Not run

Every Try it step was run on the live address; npm test passed.

## Pictures

Pending.

## Unsure

Nothing.
