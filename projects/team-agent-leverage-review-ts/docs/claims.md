# Claims

- "Verdicts and numbers are computed before the model is asked." | src/app.ts:23 | read createApp
- "A reply that is not usable falls back to the brief written by code." | src/app.ts:66 | npm test fallback cases
- "With a verdict of no change, words such as saves or faster reject the reply." | src/brief.ts:135 | npm test validator case
- "With fewer than six pull requests in either the assisted or the plain group, the app says so and does not call the model." | src/measure.ts:41 | live page for Theo; npm test too little never calls the model
- "It compares median hours to merge plus fix time, with a resampled 95% interval." | src/measure.ts:47 | read measure
- "Five sample replies run through the checks: one is accepted and four are rejected, each with its reason." | src/evalrun.ts:60 | live page for Dana
- "The team of seven, their twelve weeks of work and their estimates are invented." | src/data.ts:38 | read build
- "Correct calls per planted class over ten generated teams" | src/evalrun.ts:6 | live Eval tab
- "Dana says 40% and measures -8%" | src/data.ts:41 | live Team tab
- "A reply citing another engineer's pull request, written as PR- and its number, is rejected." | src/brief.ts:113 | Try to break the checks on the live page: PR-101 rejected
- "A reply can still call -8% an improvement." | src/brief.ts:119 | live model reply for Dana was accepted doing so

## Not run
- The Dockerfile was not built.

## Pictures
pending

## Unsure
none
