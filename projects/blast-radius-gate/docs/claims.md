# Claims: blast-radius-gate

- "Reach is compared before and after." | internal/gate/eval.go:95 | go test ./...; live: #318 showed four new targets.
- "The gate reads the plan, not the source." | internal/gate/plan.go:22 | go test ./...; read the reader.
- "Some unreadable policies block the merge." | internal/gate/reach.go:150 | TestUnknownPolicyBlocks passed.
- "Rules are written in Rego." | policy/gate.rego:1 | go test ./...
- "An exception needs an owner, a reason and a number of days." | policy/gate.rego:121 | TestExceptions; live: two waived, pass with exceptions.
- "Critical findings cannot be waived." | policy/gate.rego:121 | TestExceptions.
- "The reason has at least 10 characters and the days run from 1 to 30." | policy/gate.rego:121 | TestExceptions.

## Not run
- plan.sh was not run here (no Terraform).

## Pictures
Pending.

## Unsure
Nothing.
