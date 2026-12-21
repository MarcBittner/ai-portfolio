# Terraform modules

Reference HCL for the modules the landing-zone planner renders into `accounts/<account>/<env>/`.

- `modules/state-backend` — S3 remote state bucket with versioning, Block Public Access and a customer-managed KMS key.
- `modules/service-baseline` — scoped workload role, data bucket and encryption.
- `modules/org-account` — account factory entry (`aws_organizations_account`) under an OU.

The planner in `src/terraform_modules_state_org_planner/render.py` generates the per-account files
(`versions.tf` backend block, `main.tf` module calls with pinned module versions, `state.tf`,
`prod.tfvars`) and the account-factory entry, so the backend and module layout follows the
chosen account, state and guardrail options.
