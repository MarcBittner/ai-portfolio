# What was run for each strong sentence and number in the README

- "The sample workflow has five problems." | web/src/core/flow.test.ts:32 | vitest; counted by hand: two on Quick drafter, one each on Past work library, Email rush ideas and Email the ideas
- "Its normal test run finished without an error and never reached three of them." | web/src/core/flow.test.ts:63 | vitest; by hand: a standard brief skips Quick drafter and Email rush ideas, which hold 2 + 1; the banner says 3
- "Press Fix all, which now counts 4." | web/src/App.tsx:209 | pressed in a browser at 1360 and 390 px, and as a double click at 1360 px
- "It ends with "Nothing would go outside the agency."" | web/src/core/flow.test.ts:110 | vitest on both briefs, and pressed in a browser
- "The tool now sees [Product name]." | web/src/core/flow.test.ts:104 | vitest; also with an empty field, quotation marks, dollar signs and a client name inside the product name (review.test.ts)
- "Rules give the verdict." | web/src/core/rules.ts:160 | read the code: the check has no model call, and it runs the same with no model connected
- "A repair is offered only if a fresh check no longer finds the problem and finds no new blocking one." | web/src/core/fixes.ts:207 | vitest, with a case where hiding does not work and no repair is offered
- "It counts only if the person was shown that draft and a later step reads the yes." | web/src/core/rules.ts:124 | vitest, 9 cases in trace.test.ts. An approve-only button that cannot time out also counts, as it has no other answer
- "A reply with a new figure or a changed placeholder is replaced by a plain draft made by rules." | web/src/core/draft.ts:5 | vitest, and a stand-in model that wrote 73%: set aside, and the page said so
- "Tests: the five repairs are applied in all 120 orders, each checked on a standard and a rush brief." | web/src/core/flow.test.ts:88 | vitest; 5 x 4 x 3 x 2 x 1 = 120
- "Code that does not end is stopped after four seconds." | web/src/run.ts:5 | pasted a workflow with while(true): stopped, and the page said why
- "it runs in a web worker whose security policy blocks outside addresses" | src/preflight/main.py:22 | pytest for the header; pasted code that called fetch and importScripts in Chromium: both blocked
- "Limits: up to 200 steps." | web/src/core/parse.ts:5 | size.test.ts, and a 200 step workflow with 199 problems pasted in a browser: shown in 0.9 seconds
- "Fix all is offered for up to 12 problems." | web/src/App.tsx:15 | read the code; pasted a workflow with 199 problems: the button is not there and the page says why
