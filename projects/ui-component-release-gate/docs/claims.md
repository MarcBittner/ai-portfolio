# Claims

- "**A button with neither text nor a label does not compile.**" | web/ds/Button.tsx:3 | read the types; npm run ci type check passed
- "**The audit runs in your browser.**" | web/a11y.ts:7 | pressed Audit broken variant on the live demo: button-name
- "**One violation holds the release.**" | web/gate.ts:18 | live demo: ticked icon-only, verdict hold
- "**The image build stops on a failed stage.**" | scripts/ci-report.mjs:35 | npm run ci locally: all stages ok
- "**Budgets:** 2500 ms for largest content paint, 0.1 for layout shift, 200 ms for interaction delay and 800 ms for first byte, judged at the 75th percentile." | src/rum.ts:3 | read the code
- "**Data:** timing values are kept in server memory, at most 2,000, shared by all visitors." | src/rum.ts:48 | read the code

## Not run

The Docker image build and the tests in e2e/.

## Pictures

Pending.
