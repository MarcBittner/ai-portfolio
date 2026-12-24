# Claims

Run on a local copy (Node 22, `npm start`) with a scripted Chromium.

- "2 of 14 questions can be answered from the site, 9 are lost to a crawler rule or to JavaScript, and 8 of 56 citations are the shop's." | src/audit.js:78, src/audit.js:79, src/audit.js:63 | Read the three tiles on first load. 56 is 14 questions times 4 engines.
- "The first tile goes to 11 of 14 and the second to 0." | src/audit.js:44, test/audit.test.js:49 | Replaced robots.txt, ticked the box, ran the audit: 11, 0 and 8 of 56.
- "The third stays at 8 of 56." | src/audit.js:80, src/audit.js:81 | Same run.
- "Each question gets one next step." | src/audit.js:45, src/audit.js:29 | `npm test` checks one question for each of the six steps. The limit is read from the match rule.
- "Crawler rules are read by the published standard." | src/robots.js:1, src/robots.js:41, src/robots.js:46 | `npm test` covers the named group, the longest rule and the tie. The limits are read from the code: full name match, no decoding.
- "Blocking the training bot does not count against you." | src/audit.js:6, test/audit.test.js:57 | Removed the GPTBot block and ran the audit: no tile changed.
- "Fixing access changes what can be read, not who is cited." | src/audit.js:80, test/audit.test.js:49 | Same run: citations stayed at 8 of 56.
- "The app asks no search tool, so it cannot show that a fix worked." | src/audit.js:35 | Citations come from `src/data.js`. The code makes no outgoing request.


## Not run

- The live address: this network refuses it, so the steps were done on a local copy.
- `docker build`: no Docker service here. The commands under Run it were run instead.

## Pictures

- `docs/main.webp` and `docs/after.webp` are linked and still to be made.

## Unsure

- `package.json` names no licence. The badge follows the LICENSE file of the repository.
