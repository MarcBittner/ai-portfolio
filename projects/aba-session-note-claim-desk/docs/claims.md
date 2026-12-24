# Claims

- "The model proposes codes and nothing else." | src/llm.ts:39 | read resolveUnmapped
- "A proposal needs confirmation." | src/server.ts:92 | read; npm test
- "A model answer is checked." | src/llm.ts:46 | npm test: answer outside the candidates rejected
- "Overlapping times block submission." | src/adjudicate.ts:9 | local page: button off on the overlap sample
- "Units: minutes are summed for each code over the note, then 15 minutes make a unit and a remainder of 8 or more adds one." | src/adjudicate.ts:5 | npm test
- "Evaluation: 33 labelled lines." | src/eval.ts:10 | npm run eval
- "The gate blocks a version that codes a line wrong, sends over 30 percent to staff, or gets fewer right than the current one." | src/eval.ts:53 | npm run eval: v0 and v2 blocked
- "State: each page load has its own ledger, held in memory only." | src/server.ts:21 | read
- "Limits: a note holds at most 40 lines, and the rules look for fixed words, in any order." | src/notes.ts:21 | read

## Not run

- A real model: no gateway set for the local walk.
- No live address: the project's demo address redirects to the code.

## Unsure

- none

## Pictures

- none: no live demo to take them from
