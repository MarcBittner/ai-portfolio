# Terraform standing access gate

A merge check for zero standing privilege on AWS. When a Terraform change gives a person permanent access, the gate blocks it and writes the just-in-time grant that should replace it.

**Live:** https://terraform-standing-access-gate.demo.tanglement.ai

![A blocked pull request and the grant suggested instead](docs/screenshot.png)

## Try it (about three minutes)

1. The page opens on pull request #214, blocked: one person gets a broad managed policy and a long-lived access key to read some logs.
2. Press **Suggest a just-in-time grant**. You get Terraform for a role limited to those logs, assumed with MFA, that stops working after two hours. The same gate checks it.
3. Try to approve it as the requester, then approve it as the on-call lead.
4. Press **Try an over-broad ask**. It is refused.
5. Open #215 (a break-glass role with 12-hour sessions and no MFA) and #216 (#214 done properly), or paste your own Terraform.

## Why it is built this way

* **Rules decide, the model reads.** A merge verdict never depends on a model, so it is repeatable and testable.
* **The model cannot widen a grant.** It only names a task, a service and a duration. Actions and resource ARNs come from a fixed list, and the request's own words must ask for the task.
* **A suggestion has to pass the gate.** A grant whose Terraform fails the rules cannot be approved.
* **Expiry is in the policy.** AWS stops honouring the role at the timestamp, so nothing depends on a cleanup job.
* **Works without the model.** A keyword parser takes over, and the page says so.

## Run it

```sh
./run.sh                      # web page on :8080
./run.sh lint path/to/change  # CI mode: exit 1 blocks the merge
./run.sh eval                 # policy tests
go test ./...
```

In a GitHub Actions workflow, `go run ./cmd/standinggate lint infra/` prints findings as annotations on the pull request.

Set `LLM_GATEWAY_URL` to any OpenAI-compatible endpoint to enable the model.

## Technical details

Go, standard library HTTP, HashiCorp's HCL parser and a YAML parser. One static binary in a distroless image, no database. The policy engine started from [access-change-pr-gate](../access-change-pr-gate).

| Rule | Blocks |
|---|---|
| STAND001 | a policy attached to an IAM user or group |
| STAND002 | a long-lived access key |
| STAND003 | an IAM Identity Center account assignment with no end date |
| STAND004 | PowerUserAccess or IAMFullAccess |
| STAND005 | role sessions longer than one hour |
| STAND006 | a person assuming a role without MFA |
| IAM001 to IAM005 | wildcard actions, writes on any resource, escalation paths, open or unpinned trust |
| RBAC, workload, secret rules | the Kubernetes checks behind `POST /admit` (`admission.k8s.io/v1`) |

* Grants last at most four hours. Both the trust policy and the permission policy carry a `DateLessThan aws:CurrentTime` condition.
* The requester name is validated before it is written into Terraform.
* The audit log is hash-chained and held in memory.

Limits: Terraform is read without a plan, so values built from variables or data sources cannot be evaluated. Nothing is applied to a real account; in a real setup the approved Terraform would go through the normal pipeline. Requester and approver are typed names, not authenticated identities. The policy tests were written with the rules, so they catch regressions and do not measure coverage.
