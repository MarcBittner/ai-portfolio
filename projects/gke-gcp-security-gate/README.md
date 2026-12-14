# gke-gcp-security-gate

A policy-as-code security gate for a Google Cloud, Kubernetes (GKE) and Terraform estate. It reads a `terraform plan` in CI and blocks the changes that make a platform easy to attack: an open GKE API endpoint, a privileged pod, legacy node metadata, a public bucket, a secret written into state, a primitive IAM role, an image on a mutable tag. Each finding quotes the plan line and the fix. The same synthetic estate shows least-privilege IAM, firewall exposure, database recovery and drift, with every fix a proposal that needs approval. An AI explains each result; code decides every verdict.

**Live:** https://gke-gcp-security-gate.demo.tanglement.ai · Synthetic estate, fictional names, counts and prices.

A variant of [gcp-secure-delivery-review](../gcp-secure-delivery-review) with GKE rules added to the plan gate.

## Try this (about 3 minutes)

1. Press **1. Analyze the foundation**. Five findings appear, most urgent first: a Postgres port open to the whole internet, four workload service accounts holding the primitive editor role, a customer-data database with a 3-day backup window, a deploy pipeline using a 412-day-old service account key, and 14 resources changed by hand outside Terraform.
2. Press **2. Try the unsafe change**. Deleting the open firewall rule is **blocked**: 1,420 connections from a partner range in the last 7 days would be dropped. Press Approve to see the refusal; it lands in the audit log.
3. Press **3. Fix it in a safe step**. Restricting the rule to the observed partner range passes. Approve it, then Apply (simulated); the findings are recomputed. Open the Terraform finding too: reconciling 14 resources is blocked (limit 8 per apply, 1 replacement), so it comes in waves of 8, 4, 1 and 1.
4. Press **4. Gate a GKE and Terraform plan in CI/CD**. A new inference cluster is blocked for three reasons: its API endpoint accepts 0.0.0.0/0, a node pool uses the legacy metadata server, and a pod runs privileged. The fixed variant passes. Then try the release plan sample:  A release of the push-delivery service grants `allUsers` read on a campaign asset bucket, writes an SMS provider key into Terraform state with `secret_data`, and deploys the image by the mutable `:latest` tag. Each rule quotes the exact plan line and the plan is blocked. Pick *The same release with the guardrails met* (a named group, a sensitive value, an image pinned by digest) and it passes. Three more plans cover public ingress plus editor plus a service account key, a production database replaced by a version bump, and a clean change. Paste your own plan to try it.
5. Press **5. Evidence and eval**. The SOC 2 control table is computed from the configuration (it turns green as you apply fixes), followed by per-class precision and recall over generated estates and 100 labelled plans.

The explanation text can come from a free hosted model or a small CPU model. The page says which one answered, and shows "offline rules" when none did or when its answer used a number the code did not compute.

## Why this fits a security engineer role on GCP, GKE and Terraform

- **Tooling that catches mistakes before production.** The gate is the CI/CD automation a security engineer builds so a developer cannot ship an open cluster endpoint or a privileged pod by accident.
- **Secure-by-default infrastructure.** Rules are written for Terraform plans on GCP and GKE, the way a hardening standard is enforced rather than documented.
- **Threat modelling with numbers.** Each estate finding says what an attacker gets and each fix carries a blast-radius check.
- **Security in the age of LLMs.** The model only explains; a reply is dropped when it states a number the code did not compute.

## Why it is built this way

- **The code decides, the model explains.** Permission counts, traffic, costs and verdicts come from small tested functions. A model reply is kept only if every figure in it appears in the computed facts.
- **Changes are proposals.** Each has a diff, a before and after, and a blast-radius check (principals touched, observed usage covered, live traffic, cost, apply size, replacements, state lock, deploy in flight). Approve then apply, both audited. Findings are recomputed after each change, so one can unblock another.
- **Policy as code on plans.** The plan reviewer is a handful of rules over the plan text: open ingress, primitive roles, stateful replacement, long-lived keys, public buckets, secrets in state and images on mutable tags. It quotes line numbers; the model only restates what the rules found.
- **Evidence from the same numbers.** The compliance table reads the same counters the findings use, so the evidence and the fixes cannot disagree.
- **Works offline.** No key is needed; the model is an optional switch.

## Run locally

```bash
cd projects/gke-gcp-security-gate
./run.sh setup
./run.sh demo      # the findings in the terminal
./run.sh serve     # http://127.0.0.1:8023
./run.sh test
./run.sh eval
```

## Technical details

- Python 3.11, FastAPI, pydantic; one static page, no build step, no database. Estate state is rebuilt from the seed plus the list of applied change ids the page sends, so the server holds only approvals and an audit log per session (300 sessions kept). Container: `Dockerfile`, serves on `$PORT`, `GET /health`.
- `sim.py`: permissions are sets per role (editor is the union of the nine predefined roles plus six destructive ones, 24 in all). Unused permissions are granted minus observed use. `min_cover` is a greedy smallest set of predefined roles covering observed use. Backup cost is storage x $0.08 x (1 + 10% per retained day beyond the first) plus 15% for point-in-time logs. Drift is ordered in-place first, replacements last.
- `advise.py`: five detectors (a firewall rule open to 0.0.0.0/0 on SSH, RDP, MySQL, Postgres or Redis; service accounts with a primitive role; PHI instances short on retention under 14 days, PITR, deletion protection or a restore test within 90 days; a pipeline key older than 90 days or missing plan approval or policy check; Terraform resources drifted). `blast()` checks principals per change (2), observed permissions covered, projects touched, live traffic dropped, service projects, cost delta, apply size (8), replacements (1), state lock and deploy in flight. A blocked change offers the largest passing wave or the narrower rule. `converge()` applies every passing proposal until none remain.
- `planreview.py`: ten rules over `terraform plan` text, matched per resource block with comment lines ignored; verdict `block`, `needs_approval` or `pass`.
- `explain.py`, `llm.py`: client for the shared free gateway (`LLM_GATEWAY_URL`, `POST /v1/chat/completions`), visitor id forwarded; a "busy" 429 is retried, hourly or daily limits are final; tiers `fallback` and `offline` are labelled. Number validator: every figure of two or more digits in the reply must occur in the computed facts.
- `evaluate.py`: the seeded estate against its answer key, 60 generated estates (faults injected at 45% per class, near-miss negatives such as a 40-day-old key, a non-PHI database, a web rule open on port 443) and 100 labelled plans (viewer role, internal CIDR, stateless replacement as negatives). Gate: precision and recall at least 0.95 per class, at least 90% of estates converge, plan verdicts at least 0.95. The generators were written alongside the detectors, so this is a regression guard, not a benchmark.
- Limits: a role is a flat permission set, not an IAM policy tree with conditions and inheritance; traffic is two counters, not flow logs; the plan reviewer reads headers and a few attributes, not the full plan JSON. Real use would feed these from Cloud Asset Inventory, VPC flow logs, the Terraform state and `terraform show -json`.
