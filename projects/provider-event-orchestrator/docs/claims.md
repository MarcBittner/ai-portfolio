# Claims checked

- "A model reading of the request must agree with fixed rules." | src/main/kotlin/orch/Planner.kt:49 | live: contractor example, model date 2023-03-01 rejected and rules used
- "A model's proposed action has to pass code checks." | src/main/kotlin/orch/Proposals.kt:16 | live: Wrong draft rejected with two reasons
- "A gateway that answers 429 is tried up to three times." | src/main/kotlin/orch/Llm.kt:22 | second reader: stub gateway answering 429 got 3 requests
- "Approving moves no money." | src/main/kotlin/orch/App.kt:71 | live: approve added an audit entry only
- "A provider's memo is not put in the model's prompt." | src/main/kotlin/orch/Proposals.kt:65 | read the prompt text built from the mismatch; gradle test
- "Press **Plan it** on the filled-in hire request. You get the reading of the sentence and the provider steps. **Contractor in Germany** adds a human review, and **City we do not cover** is declined with no steps." | src/main/kotlin/orch/Planner.kt:41 | pressed all three live
- "A ledger edit must be within 1% of the expected amount, and a currency mismatch allows no ledger edit." | src/main/kotlin/orch/Proposals.kt:28 | gradle test (proposal validator suite)

## Not run

The Try it steps were run on the live address. gradle test and bootRun ran in a gradle:8.10-jdk21 container. No Docker image was built.

## Pictures

pending

## Unsure

none
