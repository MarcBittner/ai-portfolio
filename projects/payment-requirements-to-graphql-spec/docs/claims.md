# Claims

- "A rule only the model found starts unticked." | lib/analyze.ts:51 | npm test: model-only rules are shown but not enforced
- "A keyword match ticks itself, even in a sentence that denies the rule." | lib/analyze.ts:51 | read: enabled is the keyword hit; the patterns do not read negation
- "The attacks run real calls." | lib/scenarios.ts:79 | npm test: every attack succeeds with no rule on and is refused with all on
- "A model that does not answer is named on screen." | lib/analyze.ts:96 | npm test: offline tier and no gateway fallbacks
- "The keyword baseline has a gate." | lib/eval.ts:85 | npm run test; local page showed PASS, precision 1, recall 0.695
- "On 32 labelled sentences it needs precision of 0.9 and recall of 0.5." | lib/eval.ts:62 | counted LABELLED; read the minimums
- "All six rules are found and all six attacks say ENFORCED." | lib/samples.ts:13 | run locally with no model
- "Three rules are found and three attacks say GAP." | lib/samples.ts:19 | run locally with no model
- "a fourth gap appears" | lib/scenarios.ts:79 | unticked R1 locally: 4 gaps
- "only the first 2,000 characters of a requirement are read" | app/api/analyze/route.ts:7 | read the slice

## Not run

- The container image was not built.  No model gateway was set up.

## Pictures

pending; there is no live address, so they need a local run

## Unsure

none
