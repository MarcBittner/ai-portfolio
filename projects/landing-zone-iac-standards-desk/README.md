# landing-zone-iac-standards-desk

A desk for the platform team behind an engineering organisation. It does three jobs on generated, fictional data:

1. **Platform domains.** Shows the CI/CD platform, the Kubernetes platform and the cloud foundations layer as owned domains, each with a service target, a named risk and the next improvement, and how many of its Terraform modules pass the team standard.
2. **Landing zone.** Pick AWS or Azure, a product line, regions and environments. The desk lays out the account (or subscription) structure, carves a hub-and-spoke network out of one private block without overlap, maps identity to least-privilege access, lists the guardrails, and writes the Terraform root that builds it.
3. **IaC standards gate.** Paste a Terraform module. Nine rules run, each finding names the line, the rule and the fix, and the merge gate says pass or block.

**Live:** https://landing-zone-iac-standards-desk-demo.tanglement.ai · nothing touches a real cloud.

## Try this (about three minutes)

1. **Platform domains tab.** Cloud foundations shows 1 of 2 modules passing and names why; Kubernetes shows an add-ons module blocked on tags.
2. **Landing zone tab.** Press "Plan landing zone" with AWS. Read the account tree, the CIDR table (two regions, three environments, no overlap) and the generated Terraform. That Terraform is run through the same gate as step 4 and passes.
3. **Same tab, break it.** Press "Try an overlapping plan". The base block is too small for the plan and the desk refuses with the numbers. Switch to Azure to get management groups, subscriptions, Policy and workload identity.
4. **IaC standards gate tab.** Press "Load module with problems". Twelve findings: unpinned provider and module, a literal database password, a world-open ingress rule, missing tags, a variable with no type. Press "Load compliant module" and the gate passes.

## Why it is built this way

- Standards are code, not a wiki page: the same rule set gates a pull request, scores a team's modules and checks the generated landing zone, so the platform team holds itself to the rules it sets.
- The network plan is computed with the standard library's address arithmetic and re-checked for overlap, not drawn by hand.
- The parser reads Terraform blocks and their nesting itself; no Terraform binary is needed, so the check runs in a second.

## Technical details

- Python 3.11, FastAPI, one static page, no database. `src/lzdesk/hcl.py` (block parser with line numbers), `standards.py` (rules IAC001 to IAC009), `landing.py` (hierarchy, CIDR allocation, identity, guardrails, Terraform writer), `samples.py` (sample modules and the five-module scan).
- API: `GET /health`, `GET /api/domains`, `GET /api/samples`, `POST /api/plan`, `POST /api/lint`.
- Rules are pattern checks on the parsed blocks. They do not evaluate expressions, modules or variable values, and are not a replacement for `terraform validate` or a policy engine in the real pipeline.
- Tests: `pytest` in `tests/`, including one that requires the generated Terraform for both clouds to pass the gate.
- Hosting: one container, 256 MB, listens on `$PORT`.
