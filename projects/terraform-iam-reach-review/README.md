# Terraform IAM reach review

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://terraform-iam-reach-review.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A small change to a cloud permission can open customer data to a service nobody was looking at.
This app reads a Terraform plan, traces it to the permissions its Lambda and container services
run with, and shows a chain of evidence with its findings.

**Live demo: [terraform-iam-reach-review.demo.tanglement.ai](https://terraform-iam-reach-review.demo.tanglement.ai)**

The accounts, services and data are invented.

![A small change that reaches customer data through a shared role](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/terraform-iam-reach-review/docs/main.webp)

## Try it

1. The page opens on PR #482. The diff adds to a policy called log_shipping. The verdict is Block, because a shared role lets an internet-facing webhook read customer exports.
2. Read the chain under a finding: service, role, policy statement and data tag. Press an E chip to open an evidence record.
3. Press **Write the comment with the model**. It drafts the pull request comment.
4. Pick PR #490. The diff is harmless, but the account refused one read, so the answer is Cannot verify. Approving it is refused.
5. Pick PR #486 to see Pass, then open **Eval** to compare with a reviewer that reads only the diff.

## Screens

| Screen | What it does |
|---|---|
| Review a pull request | Verdict, diff, access gained by services, findings with evidence and the merge gate |
| Eval | Scores this reviewer and a diff-only one on labelled pull requests |

## How the AI is kept honest

- **Code decides the verdict, and the model is only asked to word the comment.** The limit: the rules check a fixed set of permissions, listed below.
- **Model text that fails a set of checks against the findings is dropped.** The limit: the checks are text matches, so a wrong sentence can pass.
- **The sample review with a refused read is answered Cannot verify, not Pass.** The limit: plans shaped differently can still pass despite a refused read.
- **Approval of a blocked or unverified review is refused by the server.** The limit: the approver name is typed and not verified.

![A finding with its chain of evidence](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/terraform-iam-reach-review/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Plan JSON] --> J[Join service, role, policy]
  L[Account read as JSON] --> J
  J --> R[Rules and verdict]
  R --> A[FastAPI page]
  A -->|on request| G[Model gateway]
  G --> C[Comment checks] --> A
  R --> Lg[(Hash chained log)]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI and Pydantic |
| Front end | One page of plain HTML with its own script |
| AI | A model behind a gateway, for the comment |
| Data | Sample plans and account reads written by code |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11 or newer. Run from the project folder, inside a virtual environment.

```bash
pip install -e ".[dev]"
pytest -q
python -m ruff check src tests
python -m iamreach eval
uvicorn iamreach.api:app --port 8080
```

Then open port 8080 on your own machine. Set `LLM_GATEWAY_URL` to use a model. Without it the comment is written by rules. To review your own plan, run `python -m iamreach` with the plan file, and `--live` with an account read.

## Technical details

- **Checked:** one read and one delete action on S3 buckets, secrets and tables tagged pii, secret or payment. Also a few IAM writes, and role passing together with function creation, against fixed sample targets.
- **Not evaluated:** conditions on Allow statements, permission boundaries, organization policies and resource policies. A policy using NotAction or NotResource is not evaluated.
- **Deny:** in a policy that can be read, an explicit Deny with no Condition key wins. A conditional Deny is not trusted to block.
- **Privacy:** there is no sign-in. Reviews are kept in server memory, and a model request includes the verdict, some findings and changed resources, and read errors.
- **Eval:** the labelled cases were written with the rules, so they catch regressions, not accuracy on unseen code.
- **Not included:** calls to a real cloud account.
