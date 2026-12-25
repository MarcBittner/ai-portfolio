# Turn a broken cloud setup into click-by-click fix steps

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://aws-console-walkthrough-lab.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Teaching the cloud console needs a real fault, the exact clicks that fix it and proof that the fix
worked. This app builds pretend accounts, most with a planted mistake, finds it, writes the steps
and tries the change on a copy.

**Live demo: [aws-console-walkthrough-lab.demo.tanglement.ai](https://aws-console-walkthrough-lab.demo.tanglement.ai)**

The account and everything in it are invented. No cloud account is used.

![A failed check and the console steps that fix it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/aws-console-walkthrough-lab/docs/main.webp)

## Try it

1. Open the page on the first scenario and press **Diagnose and write the walkthrough**. Four checks run and one fails: the security group allows SSH from a different address range.
2. Read the steps. They add your single address, show the failing checks falling from 1 to 0 on a copy, and give the CLI and Terraform for the same change.
3. Under **Variant**, pick the second one and diagnose again. The cause is now a missing route to the internet gateway.
4. Pick the last variant, a healthy case, and diagnose. No check fails and no steps are written.
5. Press **Eval table**. It shows 120 generated cases and whether the pass mark was met.

## What it does

| Part | What it does |
|---|---|
| Checks | Walks network routes and rules, access policies or public-access settings |
| Console walkthrough | Lists console clicks and values, with command-line and Terraform text |
| Trainer note | A short note from a model, or computed text |
| Dataset | Downloads records with steps that passed validation, one per line |

## How the AI is kept honest

- **Code finds the cause.** Fixed checks decide what is wrong and which change to make. Limit: they cover the faults built into the four scenarios and a simplified account.
- **The change is tried on a copy.** The checks run again afterwards, and a record that still fails is left out of the dataset. Limit: the written clicks are not run, and the same checks judge the copy.
- **The note is checked by code.** The model's text is compared with the computed facts before it is shown. Limit: invented names, spelled-out numbers and wrong advice can pass.
- **A healthy case gets no model call.** The computed note says nothing needs to change. Limit: the note is the same for each healthy case.

![The eval table with its pass mark](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/aws-console-walkthrough-lab/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> S[Seeded account builder]
  S --> D[Checks and fix plan]
  D --> P[Trial on a copy]
  P --> R[Record validation]
  A --> N[Note checks]
  N -->|trainer note| M[Model gateway, optional]
```

The starting account takes its resource ids and addresses from the seed of each variant.

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Uvicorn |
| Page | one static HTML file with an inline script |
| Model | optional chat-completions gateway, set by `LLM_GATEWAY_URL` |
| Container | Dockerfile |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/aws-console-walkthrough-lab
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest -q
.venv/bin/uvicorn consolelab.api:app --port 8000
```

## Technical details

- **Scenarios:** server login, a role denied on a bucket, a private server that cannot reach storage, and a public-bucket audit.
- **Access rules:** explicit deny, permission boundary and identity policy, with two condition operators.
- **Eval:** it compares the found cause with the planted fault, and requires a proven fix, a valid record and no false alarms.
- **Privacy:** there is no sign-in. With a gateway set, facts from a faulty case go to it when a note is not already cached. Startup requests are sent only when `PREWARM` is unset or `1`.
- **Limits:** a gateway reply of an unexpected shape can make the note request fail.
- **Not included:** a second region or account, IPv6, organisation-wide policies and real cloud calls.
