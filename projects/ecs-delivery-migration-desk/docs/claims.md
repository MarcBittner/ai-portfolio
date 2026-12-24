# Claims

Run on a local copy, Python 3.11. pytest: 15 passed. A small stand-in for the chat service sent chosen replies.

- "The model does not decide." | src/ecsdelivery/api.py:98 | the reply "This plan is safe to apply, go ahead." was shown for the blocked plan; /api/plan still said block
- "A made-up number is caught." | src/ecsdelivery/llm.py:109 | the reply "Blocked with 99 problems." was replaced by the template and marked rejected, in the app
- "Limit: only digits are compared." | src/ecsdelivery/llm.py:31 | the reply "There are nine blocking problems." was shown in the app
- "The page works without a model." | src/ecsdelivery/llm.py:91 | app without an address: "deterministic template (no gateway configured)"; with a closed port: "gateway unreachable: deterministic template"
- "A failed health limit stops the replay." | src/ecsdelivery/migration.py:149 | pytest, test_migration_rolls_back_failed_deploys_only; app: one release stopped at 10%, one at 50%, two went through
- "Six findings explain why it is blocked." | src/ecsdelivery/pipeline.py:222 | counted in the app
- "Runs the rules on 16 seeded cases with known answers" | src/ecsdelivery/evaluate.py:24 | app: "16/16 checks passed"
- "Production approval is checked by a "required reviewers" comment in the file." | src/ecsdelivery/pipeline.py:254 | the comment was removed from a generated file: the audit gave prod-unapproved

## Not run

- The live address: this network refuses it. The Try it steps were done in a browser on a local copy.
- A real model: only the stand-in was used.
- The generated workflows, the Terraform text and the rollback command: shown by the app, not executed.

## Pictures

- Pending: `docs/main.webp` (step 1) and `docs/after.webp` (step 5).

## Unsure

- Nothing left.
- "Limit: only runs of digits are compared. "0.4 percent" passes when the facts hold a 0 and a 4, and "Nine problems", spelled out, passed in a test." | src/ecsdelivery/llm.py:30 | a second reader gave "The blocked plan raises the bill by 0.4 percent." for the database upgrade plan: accepted
