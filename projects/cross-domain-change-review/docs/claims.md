# Claims checked

- "All names, networks, images and merge requests are invented." | src/changereview/changes.py:1 | read changes.py and terraform/variables.tf
- "Three rules fail, and **If one availability zone fails now** shows the database and the guard service in red." | tests/test_gate.py:36 | live page: 3 of 8 rules failed; database and guard rows showed the loss
- "All 8 rules pass and **Approve** turns on." | src/changereview/static/index.html:130 | live page after the three settings: passed, Approve enabled
- "Four merge requests from invented engineers, one of them clean" | tests/test_gate.py:27 | pytest
- "Six settings that map to Terraform variables" | src/changereview/settings.py:6 | read; six selects on the live page
- "The failed rules, the resources that failed them, the reason and a fix" | src/changereview/gate.py:159 | live page findings
- "A draft built from the findings. **Approve** is off when the last run shown failed a rule" | src/changereview/static/index.html:130 | live page: disabled on each failing change
- "The same rules on pasted plan JSON, up to 200 KB" | src/changereview/api.py:50 | pytest posts 200,001 bytes and gets 413
- "The verdict is read from a real plan." | scripts/make_plans.py:41 | read the script; the test suite found 96 recorded plans; the script was not run
- "`scripts/make_plans.py` runs `terraform plan` for the 96 combinations of settings and the app serves the recorded result." | scripts/make_plans.py:41 | pytest test_every_setting_has_a_recorded_plan
- "The plans are made from an empty state without a cloud account, so they show what would be created and not drift." | scripts/make_plans.py:19 | read the plan command
- "One gate for the page and the pipeline." | src/changereview/gate.py:152 | called from api.py, the command line and the Jenkinsfile
- "The sides meet at the guard." | src/changereview/gate.py:49 | live change 41 failed the first rule; a local plan with an inline ingress block passed
- "A finding teaches." | src/changereview/gate.py:124 | read the rules; live draft carried why and try lines
- "When it can read the plan, it exits 1 if a rule fails." | src/changereview/gate.py:197 | pytest test_gate_command_exit_codes
- "A plan that deletes a data store without replacing it is not caught." | src/changereview/gate.py:29 | local review of a delete-only plan returned not blocked

## Not run

- Terraform, `scripts/make_plans.py`, the Jenkinsfile and the Docker build.

## Pictures

- pending: added later by a script.

## Unsure

- none
