# Claims

- "A reworded reply is checked before it is sent." | src/agents.ts:24 | npm test; live run showed a model draft accepted; checkReply run on sample strings
- "A tool call is checked against the agent's list." | src/tools.ts:72 | live hostile text run showed "writer is not allowed to call billing.refund"; npm test covers missing and unknown arguments
- "A crashed run resumes from its history." | src/runner.ts:22 | live default run: crash, then new worker picked up the run
- "A crash between sending and saving does not send twice." | src/engine.ts:79 | live default run: Texts sent 1
- "Replay stops at a step it cannot find." | src/engine.ts:6 | npm test case "replay fails loudly"
- "Press Replay from history." | public/index.html:27 | live page: 10 steps read from history, 0 sent again
- "The note reports 0 texts or bookings sent again." | public/app.js:82 | live page note
- "Press Owner: \"no morning visits\" and run again." | public/index.html:28 | live page: booked Thu 1:30 pm

## Not run

- The model call was exercised on the live page only, not locally.

## Pictures

pending

## Unsure

- none
