# multicloud-guardrail-adoption

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://multicloud-guardrail-adoption-demo.tanglement.dev

![Adoption table: nine controls against four teams on three clouds](docs/screenshot.png)

Writing a security standard is the easy part. The person who owns it has to know which teams follow it across several clouds and Kubernetes, stop new breaches of it, and get teams off permanent keys and permanent admin. This demo checks four teams' configuration against one standard, shows the gaps, offers the compliant version and issues credentials that expire. The teams, files and names are invented.

## Try it

1. Press **Reset sample data**. The table reads **14 of 32 checks pass**.
2. In the **No standing admin** row, press **Fail** under **Engine build**. You see the resource that grants admin, the team's Terraform and the compliant version.
3. Press **Move Engine build to the paved road**. The count rises to **19 of 32** and the move is written to the audit log.
4. Under **Check a change before it merges** press **Check change**. The sample Terraform is blocked with 2 findings. Then press **Risky deployment** and **Send to admission webhook**: the cluster rejects it.
5. Under **Workload identity and just-in-time access** pick **bidder**, scope **admin**, approver **dana**, and press **Request certificate**: refused, because dana owns it. Choose **priya** and press again, then **Use it in 2 hours**: the service rejects the expired certificate.

## Why it is built this way

- One Rego policy answers the adoption table, the merge check and the admission webhook, so a team cannot pass review and then be refused at deploy for a different rule.
- Adoption is evaluated from the files, never typed in, so the number cannot drift from what is deployed in the sample.
- An exception needs a named approver, a reason and an end date of at most 90 days. It is counted apart from passing checks, so it cannot inflate adoption.
- Access is a certificate that expires, so nothing has to be remembered and revoked later. Admin is capped at 15 minutes, needs someone other than the owner, and is never given to an AI agent.

## Technical details

- Go, standard library HTTP server, one static page.
- Policy: Open Policy Agent as a library, rules in [`engine/policy/standard.rego`](engine/policy/standard.rego).
- Infrastructure as code: Terraform parsed with HashiCorp's HCL library (AWS, GCP and Azure resources), Kubernetes YAML.
- `POST /admit` takes a Kubernetes `AdmissionReview`. Rules that need the whole cluster (default-deny, workload identity) run only in the adoption table.
- PKI: an Ed25519 certificate authority created at startup issues X.509 certificates with a SPIFFE ID and verifies them.
- Image signatures are Ed25519 over the image digest, made at startup by a stand-in build key. It is not a registry signing tool.
- Audit evidence is a JSON download: every result, exception and credential, with a hash-chained log.
- Tests: the compliant versions pass every control, every control catches something, signatures are bound to the digest, access limits and expiry, admission and exceptions.
- Not included: sign-in, real cloud accounts, module expansion in Terraform (only `resource` blocks are read), persistence. State is in memory and shared by visitors.

```sh
docker build -t guardrails . && docker run -p 8080:8080 guardrails
```
