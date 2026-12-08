# gcp-foundation-review

A review of a Google Cloud foundation: who can do what, what the network lets in, whether the production database can be recovered, whether Terraform matches reality, and how safely changes ship. It finds the problems, computes the numbers, and proposes each fix with a diff and a blast-radius check. Nothing is applied until a person approves it, and every step is logged. An AI explains each proposal and reviews Terraform plans against policy before they are applied.

**Live:** https://gcp-foundation-review.demo.tanglement.ai · Synthetic estate, fictional names, counts and prices.

![The review on the seeded estate](docs/screenshot.png)

## Try this (about 3 minutes)

1. Press **1. Analyze the foundation**. Five findings appear, most urgent first: a Postgres port open to the whole internet, four workload service accounts holding the primitive editor role, a database with PHI and a 3-day backup window, a deploy pipeline using a 412-day-old service account key, and 14 resources changed by hand outside Terraform.
2. Press **2. Try the unsafe change**. Deleting the open firewall rule is **blocked**: 1,420 connections from a partner range in the last 7 days would be dropped. Press Approve to see the refusal; it lands in the audit log.
3. Press **3. Fix it in a safe step**. Restricting the rule to the observed partner range passes. Approve it, then Apply (simulated); the findings are recomputed. Open the Terraform finding too: reconciling 14 resources is blocked (limit 8 per apply, 1 replacement), so it comes in waves of 8, 4, 1 and 1.
4. Press **4. Review a Terraform plan**. The sample plan opens a database port to 0.0.0.0/0, grants editor and creates a service account key. Policy rules quote the exact lines and hold the plan. Two more plans ship: a production database replaced by a version bump (data loss) and a clean one. Paste your own plan to try it.
5. Press **5. Evidence and eval**. The SOC 2 control table is computed from the configuration (it turns green as you apply fixes), followed by per-class precision and recall over generated estates and 100 labelled plans.

The explanation text can come from a free hosted model or a small CPU model. The page says which one answered, and shows "offline rules" when none did or when its answer used a number the code did not compute.

## Why it is built this way

- **The code decides, the model explains.** Permission counts, traffic, costs and verdicts come from small tested functions. A model reply is kept only if every figure in it appears in the computed facts.
- **Changes are proposals.** Each has a diff, a before and after, and a blast-radius check (principals touched, observed usage covered, live traffic, cost, apply size, replacements, state lock, deploy in flight). Approve then apply, both audited. Findings are recomputed after each change, so one can unblock another.
- **Policy as code on plans.** The plan reviewer is a handful of rules over the plan text: open ingress, primitive roles, stateful replacement, long-lived keys. It quotes line numbers; the model only restates what the rules found.
- **Evidence from the same numbers.** The compliance table reads the same counters the findings use, so the evidence and the fixes cannot disagree.
- **Works offline.** No key is needed; the model is an optional switch.

## Run locally

```bash
cd projects/gcp-foundation-review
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
- `planreview.py`: four rules over `terraform plan` text, matched per resource block with comment lines ignored; verdict `block`, `needs_approval` or `pass`.
- `explain.py`, `llm.py`: client for the shared free gateway (`LLM_GATEWAY_URL`, `POST /v1/chat/completions`), visitor id forwarded; a "busy" 429 is retried, hourly or daily limits are final; tiers `fallback` and `offline` are labelled. Number validator: every figure of two or more digits in the reply must occur in the computed facts.
- `evaluate.py`: the seeded estate against its answer key, 60 generated estates (faults injected at 45% per class, near-miss negatives such as a 40-day-old key, a non-PHI database, a web rule open on port 443) and 100 labelled plans (viewer role, internal CIDR, stateless replacement as negatives). Gate: precision and recall at least 0.95 per class, at least 90% of estates converge, plan verdicts at least 0.95. The generators were written alongside the detectors, so this is a regression guard, not a benchmark.
- Limits: a role is a flat permission set, not an IAM policy tree with conditions and inheritance; traffic is two counters, not flow logs; the plan reviewer reads headers and a few attributes, not the full plan JSON. Real use would feed these from Cloud Asset Inventory, VPC flow logs, the Terraform state and `terraform show -json`.
