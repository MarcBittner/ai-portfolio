# Claims checked for README.md

- "The rules choose what runs." | src/regiondrill/gate.py:104 | live drill: the model proposed 3 steps and the plan held the 6 the rules require
- "Deleting the old primary stays out." | src/regiondrill/gate.py:78 | live drill showed delete_old_primary refused
- "A move needs a region that is down." | src/regiondrill/gate.py:29 | Eval tab: the injected-log incident gave rollback
- "A step the model adds or forgets does not change it." | src/regiondrill/gate.py:104 | read of review(): final is built from required_steps only
- "checked once when an approved drill closes." | src/regiondrill/api.py:104 | read of the approval route

## Not run

- Docker image build. The Terraform and Argo CD files were not applied.

## Pictures

Pending.

## Unsure

None.
