# Claims

- "Findings and verdicts come from code, and the model only words a comment." | src/tipr/review.py:100 | live demo: findings shown with no model box ticked
- "A model comment is checked for upper-case finding codes and .py or .ts paths that the review lacks." | src/tipr/review.py:189 | read verify_narration; pytest
- "The tenant rule searches the filter near a lookup on an added line for a tenant key's name." | src/tipr/review.py:112 | review() on where: { id, orgId: args.orgId } and on table invoice: no finding
- "The gate compares the host name it reads from a web address with a list." | src/tipr/agentguard.py:25 | live demo evil.example blocked; gate() allowed https://evilcharts.internal/x

## Not run

- The model comment box was not ticked on the live demo.

## Pictures

Pending.

## Unsure

Nothing.
