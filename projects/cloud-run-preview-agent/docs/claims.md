# README claims

- "The agent follows written rules and fixes three of them." | src/previewagent/gate.py:10 | read FIXES; test_agent_fixes_public_access_itself passed
- "The limit: the model plays no part in these decisions, and the rules cover only what [gate.py](src/previewagent/gate.py) lists." | src/previewagent/agent.py:20 | read run(): no model call
- "The policy gate reads the plan, not the request." | src/previewagent/gate.py:18 | read findings(plan)
- "The limit: apart from deletions it looks at a few resource types, so an IAM binding resource that lists all users is not caught." | src/previewagent/gate.py:28 | fed such a binding to findings(): empty list
- "A model may write the comment, and code checks the draft." | src/previewagent/comment.py:27 | test_model_comment_that_drops_a_finding_is_replaced passed
- "The limit: the verdict is not checked, so a draft that calls a failed preview ready can pass." | src/previewagent/comment.py:27 | fed such a draft for pr-102: shown as the model text
- "The server refuses to promote a preview that is not ready." | src/previewagent/agent.py:66 | test_agent_fixes_public_access_itself passed: promote returned 409
- "The limit: it keeps no record of a run or an approval, so a direct request that says the fix was pushed is accepted." | src/previewagent/app.py:52 | test_fix_commit_passes_and_can_be_promoted posts fixed true with no earlier run
- "The app reads committed plan files for the 48 combinations of pull request and settings, so it does not run Terraform." | src/previewagent/agent.py:9 | counted 48 files in plans

## Not run

- `terraform fmt`, `validate` and `make_plans.py`: the committed plan files were not regenerated.
- `docker build`.

## Pictures

Pending. Not taken in this batch.

## Unsure

Nothing.
