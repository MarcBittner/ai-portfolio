# What backs the README

- "Ship it all breaks 8 installed versions and costs $1,027,905 on Friday." | web/src/plan.test.ts:10 | hand sum of three screens in the test; page opened for the 8
- "Ship with bridges breaks none and holds back $7,000 a week of the $39,000." | web/src/plan.test.ts:24 | `npx vitest run`; page opened
- "The old query is still valid, so query validation says nothing, but five versions cannot read the answer." | web/src/plan.test.ts:20 | `npx vitest run`; row Season passes opened
- "Two features are bridged and four are held." | web/src/plan.test.ts:39 | page opened with 14 hours
- "Schema cleanup changes from Hold to Ship, and 9,521 sessions meet an update screen first." | web/src/plan.test.ts:175 | 4,608 plus 4,913; both boxes ticked in the page
- "The page names the removed field and the one that can now be missing." | web/src/plan.test.ts:81 | faulty example pasted and checked in the page, also with both updates of step 4 still on
- "In the sample, 3 of 6 breaking changes pass GraphQL validation" | web/src/plan.test.ts:20 | graphql-js `validate` on each query
- "runs each installed query against it" | web/src/plan.ts:146 | web/src/plan.test.ts:33
- "It tries every combination of bridges that fits the hours" | web/src/plan.ts:76 | read; tests with 24, 14 and 0 hours
- "An agent can hand back a schema that breaks nobody because it left the work out." | web/src/plan.test.ts:74 | today's schema handed back
- "Your files stay in the browser tab and are not sent to the server." | src/releasedesk/main.py:24 | the server has no route that takes a body
- "One that grows counts as steady." | web/src/tables.ts:70 | web/src/plan.test.ts:160
- "an app whose queries are not in the list keeps it from turning green" | web/src/plan.ts:105 | web/src/plan.test.ts:104; a version without a query added in the page
- "It reads each value in the type it was built for." | web/src/judge.ts:89 | web/src/judge.test.ts
