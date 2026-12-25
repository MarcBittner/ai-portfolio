# Claims

- "The shared parts ask for a name in their types." | web/ds/Button.tsx:3 | a probe file with <Button /> and <TextField /> failed tsc; <Button label=""> and an svg child passed; probe deleted
- "The catalogue checks what is rendered." | web/Catalogue.tsx:15 | Chromium: each of the three cards reported one finding on the broken variant and 0 violations on the component
- "The limit: the dialog and the tabs have no audit button, and unit tests skip the contrast rule." | web/Catalogue.tsx:19 | read Catalogue(); contrast is off under jsdom
- "The Docker image is built only if the checks pass." | Dockerfile:6 | npm run ci with a probe lint error stopped at eslint, without it passed; docker build not run
- "The first failure stops it." | scripts/ci-report.mjs:35 | same probe run
- "The server does the percentile sums." | src/rum.ts:66 | curl: posted beacons, read the summary; npm test p75 case
- "The limit: anyone can post or clear results, and they are lost on restart." | src/main.ts:47 | curl with no credentials; store is an array in memory
- "A route containing `|` is accepted, and it can garble the summary or stop the server." | src/rum.ts:70 | curl: posted route a|b (202), GET /api/rum/summary crashed the process with a TypeError
- "A browser without those entry types would report zero, which reads as within budget." | web/Vitals.tsx:70 | read the observer setup; not tried in such a browser
- "Whether the CLS row fails depends on your window size and scroll position." | web/Vitals.tsx:241 | Chromium: CLS 0.056 at 1280x800, 0.163 at 390x844
- "Budgets: LCP 2500 ms, CLS 0.1, INP 200 ms, TTFB 800 ms." | src/rum.ts:3 | read BUDGET

## Not run

- The live address: this session's network does not allow it. The Try it steps were done in Chromium on a local build.
- docker build: not run.

## Pictures

Pending.

## Unsure

None.
