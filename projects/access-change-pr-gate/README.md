# Access change PR gate

A merge check for the changes that hand out access: cloud IAM, Kubernetes RBAC and workload settings. It blocks the risky ones, suggests a safer version, and replaces standing access with short, approved grants.

**Live:** https://access-change-pr-gate.demo.tanglement.ai

![The gate blocking a pull request](docs/screenshot.png)

## Try it (about three minutes)

1. The page opens on pull request #101, already blocked. Read the findings under each file.
2. Press **Ask the model for a least-privilege fix**. The rules check the answer before it is shown as accepted. The free model is small and sometimes gets rejected, which is the point of the check. It can take a minute or more.
3. Open #102 (the same change done properly) and #103 (GCP, Azure and Crossplane).
4. Send the privileged pod to the admission webhook and read the refusal.
5. Ask for access in plain English, try to approve it yourself, then approve it as someone else. Then try the over-broad ask.

## Why it is built this way

* **Rules decide, the model proposes.** A verdict never depends on a model, so it is the same every time and can be tested.
* **A model fix has to earn its place.** It must clear every blocking finding without deleting or renaming anything.
* **One rule set in two places.** The same code runs in CI before merge and at the cluster when objects are created.
* **Safe when unsure.** A policy the gate cannot read is blocked, not waved through. If the model is unavailable, the rules still work and access requests are parsed by keywords, labelled as such.

## Run it

```sh
./run.sh                      # web page on :8080
./run.sh lint path/to/change  # CI mode: exit 1 blocks the merge
./run.sh eval                 # regression gate
go test ./...
```

In a GitHub Actions workflow, `go run ./cmd/accessgate lint infra/` prints findings as annotations on the pull request.

Set `LLM_GATEWAY_URL` to any OpenAI-compatible endpoint to enable the model.

## Technical details

Go, standard library HTTP, HashiCorp's HCL parser and a YAML parser. One static binary in a distroless image, no database.

| Area | Rules |
|---|---|
| AWS IAM (Terraform and Crossplane) | wildcard actions, writes on any resource, privilege escalation actions, open or unpinned trust policies, AdministratorAccess |
| GCP, Azure | basic roles, public members, service account keys, broad role assignments |
| Kubernetes RBAC | wildcards, cluster-admin, secret reads, standing exec, escalate/bind/impersonate, public groups, unseen cluster-wide roles |
| Workloads | privileged, host namespaces and paths, root, capabilities, unpinned images, missing limits |
| Secrets | credentials written in plain text |

Critical and high block, medium asks for review.

* `POST /admit` speaks `admission.k8s.io/v1`. A cluster would register it as a ValidatingAdmissionWebhook behind TLS.
* Just-in-time grants render a Role and RoleBinding with an expiry annotation. The model's reading of the request is clamped to listed namespaces, resources and verbs, write verbs need words that ask for them, and the longest grant is eight hours.
* The audit log is hash-chained and held in memory.

Limits: Terraform is read without a plan, so values built from variables or data sources cannot be evaluated. Nothing applies or revokes grants in a real cluster; a controller would act on the expiry annotation. Requester and approver are typed names, not authenticated identities. The evaluation cases were written with the rules, so they catch regressions and do not measure coverage.
