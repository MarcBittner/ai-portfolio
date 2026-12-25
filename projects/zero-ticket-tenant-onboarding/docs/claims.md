# Claims

- "All data is invented, and nothing is created in a real cloud." | src/tenantdoor/llm.py:21 | read the source: the one outbound call is the model gateway
- "**The model only fills gaps.** Where the pattern rules read a field, their value wins." | src/tenantdoor/intake.py:81 | test_model_cannot_invent_values; live demo discarded an unsupported patient-data value
- "**Code decides what is allowed.** Broad roles, public data stores, switching off controls and a missing owner block a request." | src/tenantdoor/policy.py:21 | live demo, risky ask blocked for four reasons
- "**The audit log is hash chained.** Each entry holds the previous entry's hash, and the page checks the chain." | src/tenantdoor/audit.py:7 | test_tampered_log_is_detected
- "Scores 14 hand-written requests using the rules alone" | src/tenantdoor/evaluate.py:8 | ran evaluate.run(): 4/4, 4/4, 4/6
- "It shows two requests the rules get wrong." | src/tenantdoor/evaluate.py:21 | live demo tab 3
- "It is blocked for four reasons." | src/tenantdoor/samples.py:8 | live demo
- "State is kept in memory for up to 200 sessions, and a reload starts a new one." | src/tenantdoor/api.py:19 | read state()
- "Each session starts with six invented tenants." | src/tenantdoor/fleet.py:13 | read SEED
- "The Terraform and YAML are illustrations and are never applied." | src/tenantdoor/plan.py:10 | read plan.py: the steps are strings
- "\$25k is read as 25 dollars and "1,000 cores" as 0 cores." | src/tenantdoor/intake.py:58 | ran merge and check on that text
- "eight setup steps as Terraform and YAML" | src/tenantdoor/plan.py:14 | test_provision_then_retire asserts 8

## Not run

- A live model call from this session; the live demo answered with its fallback model.

## Pictures

Pending: a script adds docs/main.webp and docs/after.webp.

## Unsure

None.
