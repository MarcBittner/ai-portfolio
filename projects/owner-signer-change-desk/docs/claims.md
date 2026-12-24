# What backs the README

- "Someone at 24.99% is not treated as 25%." | src/shared/ownership.ts:15 | `npm test`, tests/ownership.test.ts: 49.99% x 50.01% is shown as 24.99% and does not qualify; 25% exactly does
- "If a value goes back, the earlier check and signature match again. Limit: the last six versions of each step are kept." | src/server/app.ts:60 | `npm test`, tests/plan.test.ts: undoing the sample change restores both; the cut to six read in the code
- "Nobody signs an old version." | src/server/app.ts:181 | `npm test`, tests/server.test.ts: a signature over an old address gets 409 and the difference; the same in a browser through the guided path
- "Two people can edit different fields at once." | src/shared/edits.ts:112 | `npm test`, tests/plan.test.ts: an address and an email edited from the same starting point are both kept
- "Tomas Reyd holds 24% directly, but 27% in fact, so he is now an owner who must be checked." | src/shared/sample.ts:24 | by hand: 24 + 30 x 10% = 27; Ben Achter 6 + 30 x 20% = 12; both match the page
