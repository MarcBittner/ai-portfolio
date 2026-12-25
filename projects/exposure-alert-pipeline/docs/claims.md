# Claims

- "Tested with Node 22.24; `package.json` asks for 22.18 or newer." | package.json:5 | npm test on Node 22.24.0 passed
- "A resent alert is recognised by its key." | src/pipeline.ts:75 | local scenario steps 2 and 3 answered 200 replay and 422
- "A failed notice rolls the case back." | src/pipeline.ts:122 | npm test: "a failed attempt leaves no half-written case behind" passed
- "A failing event is tried four times, then parked." | src/pipeline.ts:107 | local scenario: event 4 dead after 4 tries, Replay completed it
- "Some personal details are masked before storage." | src/pipeline.ts:33 | posted values: a password was stored as sent, an address and a phone shortened
- "The waits are at least 1, 2 and 4 seconds." | src/pipeline.ts:7 | npm test with an injected clock

## Not run

- none of the Try it steps on a live address: the demo forwards to the repository.

## Pictures

- pending

## Unsure

- none
