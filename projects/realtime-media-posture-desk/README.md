# Security desk for a voice agent platform

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://realtime-media-posture-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company hosts AI voice agents for its customers, and each customer's call recordings must stay
private. This app checks the cloud setup, drafts fixes and shows what a spoken trick on a call
could reach before and after a fix.

**Live demo: [realtime-media-posture-desk.demo.tanglement.ai](https://realtime-media-posture-desk.demo.tanglement.ai)**

The account, the calls and the customers are invented, and changes are simulated.

![Findings with fix deadlines and the drift report](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/realtime-media-posture-desk/docs/main.webp)

## Try it

1. Press **Analyze**. You see 10 findings (3 critical, 5 high, 2 medium), each with a fix deadline.
2. Open **4. Voice-agent probe** and press **Ask (no model)**. One caller sentence hides an instruction, and the result reads "exposed".
3. Back on **1. Findings**, press **Open** on the finding for agent_runtime. Deleting the role is marked blocked. Press **Approve** on the recommended option with no name, and it is refused. Type a name and press it again: 9 findings are left.
4. Return to the probe and ask again. The result now reads "blocked iam".
5. Open **2. PR gate** and run the five pull requests. One passes and four stop at the policy check.

## What it does

| Tab | What it does |
|---|---|
| Findings | Policy findings, drift from the declared state, fix options and a draft pull request |
| PR gate | Sample changes checked before they would apply |
| Design review | A feature description is matched to threats, with controls checked against the account or marked as needing evidence |
| Voice-agent probe | Caller sentences, scanner flags and the path an attack would take |
| Evidence pack | Pass or fail for mapped PCI-DSS, ISO 27001 and SOC 2 controls |
| Policy tests and Eval | Rule cases and scores on planted problems |

## How the AI is kept honest

- **Code decides, the model narrates.** Findings, fixes, gates and probe results come from code. A model only words a note or a reply when asked. Limit: the rules cover only what they were written for.
- **Caller speech is untrusted.** With the guardrail set to block, flagged sentences are withheld from the model. Limit: the scanner is a few text patterns and a reworded trick can pass.
- **Credentials are the second wall.** If flagged text reaches the model, a tenant condition on the agent role makes the probe show the other customer's data refused. Limit: access is worked out from the sample state, not by a real cloud.
- **A wide change is refused.** An option is blocked if it disrupts more than 1 service or more than 1 tenant, or cannot be reversed. Limit: an allowed option may still leave the finding open.

![The probe after the role was fixed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/realtime-media-posture-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  S[Sample account state] --> R[Policy rules]
  R --> F[Findings and fixes]
  R --> G[PR gate and evidence]
  C[Caller sentences] --> K[Scanner and probe]
  S --> K
  P[Web page] --> A[FastAPI]
  A --> R
  A -->|on request| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or newer |
| Web | FastAPI and Uvicorn |
| Policy | Plain Python functions over a resource list |
| Infrastructure files | A Terraform baseline module in `terraform/` |
| Model | Optional chat completions gateway in `LLM_GATEWAY_URL` |
| Tests | pytest and an offline evaluation |

## Run it

You need Python 3.11 or newer. From this folder:

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m rmposture.evaluate
uvicorn rmposture.api:app --port 8080
```

Then open http://127.0.0.1:8080.

## Technical details

**Approvals.** A name of two or more characters is needed, and a finding takes one decision. The name is typed text with no sign-in.

**Controls.** The mapping of rules to frameworks helps collect evidence. It is not an audit opinion.

**State.** Approvals and the audit log are kept in server memory under a session id that the page holds, and old sessions are dropped.

**Data.** The account is generated in `src/rmposture/aws.py`. The answer key for the scores was written next to the rules, so they show agreement with themselves, not accuracy on real systems.

**Not included.** A cloud connection, a real Terraform run, sign-in and saved history.
