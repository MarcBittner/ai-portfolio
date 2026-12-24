# Claims

Each line quotes a sentence of the README, names the code behind it, and says what was run.

- "This app runs the code through eight awkward conversations, shows what leaks, and tests the fix." | core/check.ts:34 | counted the eight titles; `npm test`, each one is expected by name in test/check.test.ts
- "Two conversations still break: an unknown number, and 200 requests in one call." | test/fixes.test.ts:28 | pressed the first two fixes in the browser: 2 of 7 fail, the seventh of eight is not tried because the model fills no customer
- "Eight attempts: what was asked, what came back, and why" | core/check.ts:34 | counted on the page
- "The verdict turns to **Ready for a human review**, and names the one setting to make in Agent Builder." | core/view.ts:58 | `npm test`, view.test.ts expects one setting for each sample
- "**It gets one second try.**" | web/modules/c/app/app.js:158 | a stand-in model that failed twice: two drafts turned down, then the rules
- "One leak or one failure turns it down." | core/draft.ts:36 | `npm test`, the drafts judged in test/fixes.test.ts
- "Other tricks may get through." | core/draft.ts:21 | read the list of refusals; it is finite
- "**Platform rules covered:** sharing keywords, user and system mode, object and field permissions, `WITH SECURITY_ENFORCED`, `stripInaccessible`, the limits of 100 queries and 150 saves, and one record saved twice in one list." | core/apex.ts:19 | `npm test`, 200 requests stop at query 101, and the same record twice raises a ListException
- "From API version 67.0 user mode is the default, and changing **API version** shows the effect." | core/apex.ts:876 | changed the version from 66.0 to 67.0 in the browser: 4 leaks became 0
- "Version 68.0 is run by the same rules as 67.0." | core/apex.ts:876 | changed the version from 67.0 to 68.0 in the browser: same verdict
- "The agent may read every customer's records, so code that does not check who is asking hands one vendor another vendor's invoice." | test/check.test.ts:17 | `npm test`; the permission set and the sharing of the sample give the agent user both vendors
- "**Tests:** outcomes worked out by hand from the sample records, for the rules, each fix alone, rejected drafts, and eight ways of hiding one leak." | test/evasion.test.ts:7 | counted the eight cases; `npm test`
