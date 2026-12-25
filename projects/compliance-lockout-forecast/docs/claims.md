# Where each claim is backed

- "Read the first screen: 54 people locked out on Monday 15 March." | web/src/forecast.test.ts:204 | npm test; counted by hand from sample.ts: 25 + 9 + 3 + 5 + 6 + 2 + 3 + 1
- "The count drops to 35." | web/src/forecast.test.ts:217 | npm test; by hand 54 - 19; pressed in the browser
- "Six of those 25 people stay out, because their PC does not sync or runs an old Windows." | web/src/forecast.test.ts:215 | npm test; 4 silent PCs and 2 old Windows PCs in sample.ts
- "The count is 29." | web/src/forecast.test.ts:217 | npm test; pressed in the browser
- "Monday falls to 11, but the chart climbs back to 29 on 23 March." | web/src/forecast.test.ts:229 | npm test; pressed in the browser
- "Limits: one Conditional Access policy at a time, and 50,000 rows a list." | web/src/parse.ts:22 | read the limit in the code
- "Data: 240 accounts written out in `web/src/sample.ts`, in groups small enough to count." | web/src/forecast.test.ts:202 | npm test
- "Repairs are tried before they are offered." | web/src/fixes.ts:185 | pressed Apply on four repairs: the count matched the number on the button each time
- "Exclusions are read the way Intune supports them." | web/src/assign.ts:39 | npm test, a user group and a device group excluded from the same device assignment
- "Grace is shown as a delay." | web/src/decide.ts:27 | npm test, 14 days of grace with a desk of 11 and of 29
- "The export stays in the browser." | src/lockout/main.py:14 | called fetch, sendBeacon and WebSocket from the page in Chromium: refused
