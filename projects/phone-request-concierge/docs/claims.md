# Claims

- "Rules read the call first." | src/extract.ts:77 | npm test: model never overrides what the rules found; model values must appear in the call
- "A missing field stops the booking." | src/service.ts:19 | npm test: missing time is asked, never guessed; live demo Ride, no time given
- "Listed emergency phrases go to a person." | src/extract.ts:13 | read the EMERGENCY pattern; live demo Fall (safety path)
- "The model's note gets a rough number check." | src/monitor.ts:28 | npm test: incident note rejects invented numbers; live demo rejected a cut off note
- "Rule results on 13 labelled calls, safety rows and gates" | public/index.html:61 | live demo Eval tab showed 13/13
- "up to three attempts across the providers that can serve the request" | src/dispatch.ts:21 | read MAX_ATTEMPTS
- "it opens after three failures in a row" | src/dispatch.ts:23 | read BREAKER_FAILS; src/service.ts builds a new Breaker per call
- "400 requests from a fixed seed, with one ride provider down for three hours" | src/sim.ts:5 | minutes 200 to 380

## Not run

- The container image was not built. The API tab's query was not run on the live demo.

## Pictures

pending

## Unsure

none
