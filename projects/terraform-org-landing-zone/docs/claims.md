# Claims

- "The model explains, the rules decide." | src/terraform_org_landing_zone/explain.py:46 | read explain.py and api.py: the reply only fills the note text
- "A made-up large figure drops the note." | src/terraform_org_landing_zone/explain.py:40 | explain.valid(): 42 kept, 43 rejected, no figure rejected, "9 accounts" and "nine hundred" kept
- "The direct prod move cannot be approved here." | src/terraform_org_landing_zone/api.py:128 | POST /api/approve account:move-prod-now gave 422; /api/plan with it in applied gave 200; live button disabled
- "Apply needs an approval first." | src/terraform_org_landing_zone/api.py:142 | POST /api/apply state:cmk without approval gave 409
- "A table shows the accounts in each group below the management account, and 8 findings are open." | src/terraform_org_landing_zone/model.py:120 | live page: Open findings 8
- "The count goes from 6 accounts to 8, and from 8 open findings to 7." | src/terraform_org_landing_zone/model.py:120 | live page after Approve and apply: accounts 6 to 8, findings 8 to 7
- "The eval runs the planner on the seeded setup and 60 generated ones." | src/terraform_org_landing_zone/evaluate.py:1 | bash run.sh eval: cases 61
- "The audit log lives in server memory under a random id kept by your browser tab, for the 300 most recent sessions." | src/terraform_org_landing_zone/api.py:18 | read

## Not run

- none

## Pictures

- pending

## Unsure

- none
