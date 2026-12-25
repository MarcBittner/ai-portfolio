# Terraform plan reviewer

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://terraform-policy-review-agent.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Teams that manage cloud servers with Terraform can approve a risky change without seeing it.
This app reads a Terraform plan, flags risky settings, shows what each fix would touch,
and waits for a person to approve it.

**Live demo: [terraform-policy-review-agent.demo.tanglement.ai](https://terraform-policy-review-agent.demo.tanglement.ai)**

The sample plans, resource names and accounts are invented. No real cloud is touched.

![Ranked findings from the sample plan, each with a short explanation](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/terraform-policy-review-agent/docs/main.webp)

## Try it

1. Press **Analyze the sample plan**. Five findings appear, ranked by a computed priority, with 23 resources listed beside them.
2. On the wildcard IAM policy finding, press **Open recommendation**. You see the diff, the one resource it touches and a generated test.
3. Press **Approve**, then **Apply (simulated)**. The finding goes away, and the **Audit** tab shows two entries.
4. Open the unencrypted database finding and press **Approve**. It is refused: encrypting it replaces the database, which touches 4 resources, and the limit is 3.
5. Open the **Eval** tab for scores per rule against hand-written answer keys.

## Screens

| Screen | What it does |
|---|---|
| 1. Review | Findings, recommendation, resource list and a suggested refactor of copied buckets |
| Bring your plan | Paste output from `terraform show -json`, or load a sample |
| Audit | Approve, reject and apply entries since your last analysis |
| Eval | Scores for each rule and a pass or fail gate |

## How the AI is kept honest

A model writes short risk notes on findings. Rules in Python decide what counts as a problem.

- **The model narrates, the rules judge.** The five rules, the priority, the fix and the blocked state come from code. The limit: the rules are narrow. A policy allowing every S3 action on all resources passes, and so does a security group open to all ports with a zero port range.
- **Some invented numbers drop the note.** A reply is replaced with a template, and labelled, when a run of digits in it appears nowhere in the facts. A digit from a resource name counts as a fact. Numbers written as words are not checked. Apart from length, neither is the rest of the sentence.
- **Apply waits for approval.** The apply call refuses a proposal that is not approved. The limit: the approver is whatever name is typed, since there is no sign-in.
- **A wide fix blocks approval.** The sample database fix touches 4 resources, over the limit of 3, so approval is refused. The limit: the count can miss references, such as those made through `depends_on`.
- **Agents get a review tool, not an approve tool.** The `POST /mcp` endpoint lists two tools: review a plan and list the rules.

![The blocked database fix with its four touched resources](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/terraform-policy-review-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  G[Other agents] -->|MCP| A
  A --> P[Plan parser and rules]
  A --> S[Session with audit chain]
  A --> C[Number check]
  C -->|optional| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, one static page |
| Input | Plan JSON with AWS and Azure resource types |
| AI | A model gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/terraform-policy-review-agent
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m tfpolicy.evaluate   # rewrites eval-report.md
uvicorn tfpolicy.api:app --port 8030
```

Open http://127.0.0.1:8030. Without `LLM_GATEWAY_URL` the notes are the template.

## Technical details

- **Rules.** Public access block on S3, an IAM policy that allows the literal star action on the literal star resource, SSH or RDP open to the whole internet, public blob access on Azure storage, and unencrypted database storage.
- **Fixes.** Each fix is re-run through the same rules, and the page shows whether it cleared the finding without adding one. The IAM fix is a fixed starting policy, not one inferred from use.
- **Refactor.** Copied resources of one type, three or more, can be offered as one module with `for_each` and `moved` blocks. It is a suggestion with no apply button.
- **Audit.** Entries are chained by SHA-256 hash and kept in memory.
- **Privacy.** Sessions live in memory, at most 200, oldest dropped first. With the model on, the finding, its meaning, the resource address, the number of dependents and your network address go to the gateway.
- **Limits.** Terraform is not run, so the generated tests are text. Uploads are capped by the declared request size at 500 KB and at 2,000 resources. Each analysis allows 30 explanations.
- **Not included.** Sign-in, a database, and any change to real infrastructure.
