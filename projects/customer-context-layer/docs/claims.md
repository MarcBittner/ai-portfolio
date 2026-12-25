# Claims

- "A model picks terms and writes no SQL." | src/ctxlayer/semantic.py:79 | read plan() and compile_sql()
- "Its choice is used only if its segments match those a keyword planner finds." | src/ctxlayer/semantic.py:71 | live page: "model plan did not match the question, so it was not used"; tests/test_app.py
- "Some doubtful matches wait for a person." | dbt/models/silver/match_candidates.sql:39 | approved the thomas.jr0 row: links right fell to 99.3%
- "A shared email or phone joins records, leaving out web devices with two logins." | dbt/models/silver/deterministic_edges.sql:7 | read the context pack evidence
- "A name and postcode likeness gets a score." | dbt/models/silver/match_candidates.sql:39 | rows marked competing profiles read waiting
- "Consent comes from the latest record." | dbt/macros/schema.sql:26 | Preview sync: held for no consent
- "The context pack masks contact details." | src/ctxlayer/context.py:5 | pressed a name: masked email and phone
- "**Shared state:** the app works on a copy of the warehouse that all visitors share." | src/ctxlayer/warehouse.py:21 | read reset()

## Not run

- Nothing in Try it: the steps were run on a local server and on the live address.
- The other host name, customer-context-layer-demo.tanglement.dev, timed out in headless Chromium on the machine used.

## Pictures

- Pending.

## Unsure

- Nothing listed.
