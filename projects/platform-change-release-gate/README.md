# platform-change-release-gate

A gate in front of platform changes for AWS, Kubernetes and Terraform. It reads a Terraform plan and says what is dangerous in it, decides each step of a canary rollout from how fast the error budget is burning, and checks every tool call an AI agent wants to make against a default-deny policy. Nothing is applied by the tool; it decides and records why.

**Live:** https://platform-change-release-gate-demo.tanglement.ai · Synthetic plan, fictional names and numbers.

## Try this (about 3 minutes)

1. Press **Review the seeded plan**. The verdict is **blocked**: a MySQL database that would be destroyed and recreated without encryption (data lost), port 3306 open to the whole internet, and an IAM policy that gives a review agent `Action: *`. A node-group version bump is listed as an info item with the canary advice. Paste your own `terraform show -json` output to try yours.
2. Under **Decide the rollout** press **healthy**, **slow-leak**, **bad-deploy** and **budget-spent**. The gate promotes, holds, rolls back to 0% traffic, or freezes risky releases because only 6% of the error budget is left. Each answer quotes the burn rates behind it.
3. Under **Check an AI agent's tool call** press each sample. A review bot trying a production rollout is denied; a triage agent whose input carries an AWS key or an injected instruction is denied; a deploy agent's production rollout needs a named human, and the approval button unlocks it once.
4. The audit log at the bottom shows every decision.

## Why it is built this way

- **Rules decide, nothing guesses.** Plan findings, burn rates and agent decisions are small tested functions, so the same input always gives the same answer and each answer names its rule.
- **Zero-downtime and rollback are decisions, not hopes.** Rollback needs both the 5-minute and 1-hour burn over 14.4x, which is the standard two-window alert for a 99.9% SLO, so a blip does not roll back a good release.
- **Agents get least privilege.** Unknown agent, tool or environment is denied, credentials and prompt-injection text never reach a tool, and production writes wait for a person.

## Run locally

```bash
cd projects/platform-change-release-gate
./run.sh setup
./run.sh serve     # http://127.0.0.1:8031
./run.sh test
```

## Technical details

- Python 3.11, FastAPI, pydantic; one static page, no build step, no database. The audit log keeps the last 200 decisions in memory. Container: `Dockerfile`, serves on `$PORT`, `GET /health`.
- `review.py`: rules over the `resource_changes` of `terraform show -json` (open ingress, stateful destroy or replace, unencrypted storage, single-AZ database, wildcard IAM, node-group upgrade). `infra/main.tf` is the Terraform behind the seeded plan.
- `rollout.py`: burn rate = error rate / (1 - SLO). Rollback at 14.4x on both windows, hold at 6x on the short window, p95 over 400 ms, or budget at or under 10%; otherwise promote 5 -> 25 -> 50 -> 100%.
- `agents.py`: per-agent allow list of tools and environments, secret and injection patterns, approval for production writes.
