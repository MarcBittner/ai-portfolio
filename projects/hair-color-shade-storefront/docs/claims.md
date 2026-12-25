# Claims

- "Rules choose the shades, and a model only words the reply." | src/shared/guidance.ts:72 | read answerQuestion(); npm test matching and guide cases
- "The reply is checked before it is shown." | src/server/app.ts:64 | stand-in model: a reply naming Pearl Blonde was rejected
- "The limit: a shade name written with a hyphen, an invented name or \"perfectly safe\" passes if an allowed shade is named too." | src/shared/guidance.ts:49 | stand-in model: "Midnight Plum" with Walnut, and "Walnut is perfectly safe", were both shown
- "Some cases go to a salon without asking a model." | src/shared/match.ts:19 | Chromium: the rash question answered "No model was asked"; stand-in model call count unchanged for "I had an allergy"
- "The limit: matching is by keyword, so \"lighten\" or \"I reacted badly to dye\" is missed." | src/shared/guidance.ts:42 | stand-in model was called for "I reacted badly to dye last year" and "dye gave me hives"
- "The shade list arrives as server-rendered pages." | src/client/entry-server.ts:1 | Chromium with JavaScript off: 15 shade cards
- "The order total is $27.20." | src/shared/store.ts:33 | Chromium: $27.20 placed
- "Three matches appear, starting with Walnut, each with its reason." | src/shared/match.ts:45 | Chromium: Walnut, Ash Brown, Caramel Brown
- "A finder with five lists and a reaction checkbox, a box to ask the color guide, and all 15 shades" | src/client/pages/Finder.vue:36 | Chromium: 15 cards
- "It reports 10 of 10 passed." | src/shared/evals.ts:12 | Chromium: 10 of 10 passed
- "Book a time at one of two invented salons, with a note" | src/shared/store.ts:78 | read SALONS
- "Limits: the server keeps 500 sessions in memory, lost on restart." | src/server/app.ts:13 | read session()

## Not run

- The live address: this session's network does not allow it. The Try it steps were done in Chromium on a local build.
- npx playwright install chromium and the browser test: the download host is refused here. The other 3 tests passed.
- docker build: not run.

## Pictures

Pending.

## Unsure

None.
