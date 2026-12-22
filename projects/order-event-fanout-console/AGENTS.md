# For coding agents

- Start from `docs/SPEC.md`. Add the rule and its test name there first, then the test, then the code.
- The workflow is `src/main/resources/statemachine/order-fulfillment.asl.json`. Change the file, not the interpreter, to change the flow.
- Every consumer must stay idempotent.
- Done means `gradle test` and `npm run build` in `web/` both pass.
