# Claims

- "Retirement plan teams get loan and withdrawal requests as free text, and each one has to be checked against the plan document before money moves." | src/plan.ts:1 | domain statement the demo is built around
- "The test suite runs 20 labelled messages through the keyword reader and the rules, and fails if a route or field changes." | tests/core.test.ts | npm test, 14 passed
- "It has no tool that writes." | src/mcp.ts:3 | tools/list returns two read tools (tests/app.test.ts)
- "**The model reads the request; code decides the route.**" | src/rules.ts | the route is computed only in check() and the disagreement branch of src/store.ts
