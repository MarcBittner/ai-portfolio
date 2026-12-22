# blast-radius-gate

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://blast-radius-gate-demo.tanglement.dev

![a blocked pull request: the release job would newly reach the signing key](docs/screenshot.png)

An infrastructure security team has to answer one question about every access change: if this identity is stolen tomorrow, what can the thief reach, and did this pull request make it worse? This page reads the Terraform plan for a change across AWS and Google Cloud, shows which identities would gain a path to the signing key, the secrets or the Terraform state, and blocks the merge until the access is narrowed. All accounts and names are invented.

## Try it

1. The page opens on **#318**. It is **BLOCKED**: the table shows the CI release job reaching nothing on main, and the signing key and three other crown jewels after the merge.
2. Press **Apply the paved-road fix**. The same request with only the access it needs shows **PASS**.
3. Open **#321 Let GCP analytics read the feed archive**. Read **New paths to crown jewels**: one path starts at any Google account on the internet, another crosses from a Google Cloud workload to a second service account.
4. Open **#327 Debug the node cluster from home**. Fill in **Owner** and **Reason**, then press **Request exception** twice, once for each finding. The verdict becomes **PASS WITH EXCEPTIONS**.
5. Press **Download SOC 2 evidence** to get the verdict, findings, exception and file hashes as JSON.

## Why it is built this way

- Reach is compared before and after. A list of every risky permission gets ignored; "this change gives the release job your signing key" does not.
- The gate reads the plan, not the source, so it sees what Terraform will really create. A policy that is only known after apply blocks the merge instead of passing unchecked.
- Rules are written in Rego for Open Policy Agent, so they can be reviewed and changed like any other code.
- It offers a way through: a fix that does the same job, or an exception with an owner, a reason and an end date. Critical findings cannot be waived.

## Technical details

- Go 1.22, standard library HTTP server, Open Policy Agent embedded as a library. One static binary in a distroless image; the page is plain HTML and JavaScript.
- `terraform/` holds the sample AWS and Google Cloud code. `plans/` is the output of `terraform show -json` for each change, with unused sections removed. `scripts/plan.sh` rebuilds them without a cloud account.
- `internal/gate/reach.go` builds the identity graph: role trust, inline policies, `sts:AssumeRole`, self-granting IAM actions, Google service account impersonation, project roles and trust from Google into AWS. `policy/gate.rego` turns the plan and the new paths into findings.
- Tests cover the verdict and rules for every sample change, the new paths, exception refusals, unknown values, bad input and each HTTP route.
- Not included: managed and customer-managed AWS policies (they block as unchecked), resource policies, service control policies, permission boundaries and policy conditions (an allow with a condition is treated as an allow), Google custom roles, sign-in, stored history, and resource types other than IAM roles and their policies, Google project, secret and service account bindings and keys, EKS clusters and security groups. Exceptions last only in your browser tab.

```sh
docker build -t blast-radius-gate . && docker run -p 8080:8080 blast-radius-gate
```
