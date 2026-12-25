# Claims

- "You see its six pipeline stages and a Terraform plan with 2 to add, 2 to change and 1 to destroy." | src/redbird_demo/plan.py:13 | browser, r-103: those counts
- "Open the **Determinism and SLO gate** tab and press **Replay 20 runs**: 16 of 20 match." | src/redbird_demo/engine.py:66 | browser, r-103: 16 of 20 match, blocked at run-03 step average
- "A release whose replayed output differs from the live one is blocked." | src/redbird_demo/service.py:60 | browser r-103 blocked; r-105 and r-104 replay 20 of 20
- "A spent error budget blocks a release even when the replay matches." | src/redbird_demo/slo.py:12 | browser r-105: 20 of 20 and blocked, 0.1600% errors against 0.10%
- "A plan that deletes a database instance, file system or storage bucket is blocked." | src/redbird_demo/plan.py:43 | summarize with a delete of each: blocked; rds cluster and dynamodb table deletes passed
- "The target checklist is read from the Terraform variable files." | src/redbird_demo/targets.py:21 | browser Targets: cloud 5 of 5, private VPC 4 of 5, on-prem 2 of 5
- "**Terraform and the workflow:** shown on screen and never applied." | src/redbird_demo/api.py:92 | read: the files are only read and returned
- "**Error budget:** the target is 99.9 percent success over 30 days." | src/redbird_demo/slo.py:8 | browser r-104 showed Availability (30 days) 99.9%

## Not run

- Terraform itself and the release workflow: the app does not run them either.

## Pictures

Pending.

## Unsure

None.
