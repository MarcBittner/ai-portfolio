# Claims

- "The service, accounts and figures are invented. Nothing touches a real AWS account." | src/terraform_modules_state_org_planner/api.py:145 | imports and calls read: no AWS client; apply only writes "applied (simulated)"
- "The model writes a note and code decides." | src/terraform_modules_state_org_planner/explain.py:39 | stub model server: replies changed only the note text, never findings or checks
- "Findings, checks, diffs and files come from fixed rules." | src/terraform_modules_state_org_planner/model.py:219 | POST /api/plan and /api/render with no model set
- "The note gets a rough figure check." | src/terraform_modules_state_org_planner/explain.py:34 | stub replies: "9999" rejected, no figure rejected, "costs $0.30 extra" accepted
- "The apply call asks for approval first." | src/terraform_modules_state_org_planner/api.py:136 | POST /api/apply unapproved gave 409; approve of the direct move gave 422
- "The browser holds the list of applied changes, though, so a hand-made request can put the blocked move into a plan." | src/terraform_modules_state_org_planner/api.py:67 | POST /api/plan with applied account:move-prod-now returned 8 accounts
- "The direct production move is marked blocked." | src/terraform_modules_state_org_planner/model.py:193 | pressed step 2 on the live page: live_state_move FAIL, button disabled
- "Accounts go from 6 to 8, and the audit log records both actions." | src/terraform_modules_state_org_planner/api.py:145 | ran on the live page
- "Scores the findings on the sample and 60 generated setups" | src/terraform_modules_state_org_planner/evaluate.py:79 | GET /api/eval gave cases 61 (60 plus the sample)

## Not run

- Nothing skipped. Try it steps were run on the live address.

## Pictures

- Pending, added later by script.

## Unsure

