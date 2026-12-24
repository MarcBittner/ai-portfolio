# Where the README's numbers and strong words come from

- "The view and the flow now get through, but the form does not, and 23 returned payments would read *On hold*." | web/src/core/rehearse.test.ts:74 | `npm test`, and the box ticked in the built page; the 23 is the invented row count in web/src/core/sample.ts:208
- "The import goes in, but the upgrade cannot be applied: a view there still uses the column the release deletes." | web/src/core/rehearse.test.ts:298 | `npm test`, and the box ticked in the built page after step 4
- "**An option number with two meanings keeps the release plan closed while rows use it.**" | web/src/core/rehearse.test.ts:144 | `npm test`; choosing the release does not close the finding until the row count is 0
- "Its unmanaged layer hides the new version even when nothing in it differs." | web/src/core/rehearse.test.ts:43 | `npm test`; the sample flow in production equals the one in 2.3.0.0 and still hides the new one
- "The page is served with `connect-src 'none'`, so its scripts cannot send requests." | src/rehearsal/main.py:27 | `pytest`, and `fetch` called inside the built page in Chromium, which the browser refused
