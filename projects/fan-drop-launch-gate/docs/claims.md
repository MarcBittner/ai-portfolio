# Claims

- "The model only picks fixes by id." | src/propose.ts:30 | npm test and npm run eval: invented id dropped, 21/21 passed
- "Tests require allowed actions as well as denied ones." | src/suite.ts:20 | npm run eval passed; trap fix checked in the eval rows
- "A simulator grades the model's plan." | src/capacity.ts:25 | local run: code plan 5 s, 2 shards, queue on passed; naive failed
- "A missing or failing model is labelled." | src/propose.ts:58 | local run with no gateway: both buttons showed "Answered by code, not a model"; column read "Model's plan"

- "21 checks of rules, capacity and gate" | src/eval.ts:1 | npm run eval printed 21/21
- "On Node 22, `npm test` fails because of how it names the test folder." | package.json:9 | npm test on Node 22.24 failed, on Node 20.20 passed 17
- "**Simulator:** the busiest moment is three times the average, 40% of fans pre-save and the origin takes 400 requests a second." | src/capacity.ts:9 | read LIMITS; npm run eval passed
- "**Code tuner:** it searches 640 plans for the cheapest passing one, and returns none when no plan passes." | src/capacity.ts:56 | read tune: 5 cache times, 2 queue settings, 64 shard counts

## Not run

- the steps on the live address: the demo forwards to the repository.
- the steps with a model gateway.

## Pictures

- pending

## Unsure

- none
