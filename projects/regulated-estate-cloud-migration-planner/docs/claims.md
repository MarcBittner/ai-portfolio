# Claims checked for README.md

- "Rules decide first." | src/estate/classify.py:66 | live plan showed rule placements without a model tag
- "A keyword beats the model." | src/estate/classify.py:96 | live settle-01: model said ecs, keyword ec2 won
- "A bare guess goes to a person." | src/estate/classify.py:98 | live fraud-score: model guessed ecs, a person decides
- "The samples' Terraform passes the lint." | src/estate/plan.py:33 | plan.build of the three samples gave 0 findings
- "Checks pasted Terraform against eight rules" | src/estate/lint.py:14 | read
- "hosts move after everything they depend on." | src/estate/model.py:70 | live cycle sample gave the cycle error; waves printed for the samples
- "A cycle is reported as an error." | src/estate/model.py:73 | live cycle sample

## Not run

- Docker image build. No generated file was applied.

## Pictures

Pending.

## Unsure

None.
