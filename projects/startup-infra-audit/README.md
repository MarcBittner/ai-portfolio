# Startup infrastructure audit

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://startup-infra-audit.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A small company often has cloud settings that nobody has checked. This app reads the
configuration files, ranks what to fix first, and offers a patch for many of the problems.

**Live demo: [startup-infra-audit.demo.tanglement.ai](https://startup-infra-audit.demo.tanglement.ai)**

The sample company and its files are invented.

![The ranked findings and scores for the sample files](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/startup-infra-audit/docs/main.webp)

## Try it

1. Press **Audit the sample repo**. You see scores and 23 findings in 7 files.
2. Press the first finding, about a firewall that opens SSH to the internet. Press **Explain for a security questionnaire**. The answer appears with a label.
3. Press **Apply the fix**. The files are scanned again and the panel reports the fix.
4. Apply the fix for **Non-production instance is oversized**, then for **Dependency install is not cached**. The totals show $420.48 a month off the bill and 300 CI minutes a week.
5. Open **Build pipes a download into a shell**. **Apply the fix** is disabled. Then press **Show the patch** for one combined diff.

## Screens

| Screen | What it does |
|---|---|
| Audit | Scores, findings in fix order, the code behind each, fixes, a combined patch and a short brief |
| Bring your files | A box for pasting one Dockerfile, workflow, Terraform file or Kubernetes Deployment |

## How the AI is kept honest

- **Code finds the problems and writes the fixes.** A model is asked only for wording. The limit: rules match text patterns, so a firewall open on ports 0 to 65535 in an AWS security group is not flagged.
- **A fix is re-scanned before it is kept.** It is refused if the finding's count does not drop or another finding appears. The limit: only these rules look, and a cleared finding does not prove the file is safe or valid.
- **Model text is checked for new digit runs.** Each run of digits in the text to be shown must also appear in the facts sent. The limit: numbers written other ways, reused numbers and false statements pass.
- **Some findings get no automatic fix.** A piped download and a secret build argument are left for a person. The limit: some offered fixes use bundled choices, such as a private address range.

![A finding with no automatic fix and the combined patch](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/startup-infra-audit/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> S[Session in memory]
  S --> R[Rules and fixes]
  A --> W[Wording]
  W -.optional.-> G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Uvicorn, Pydantic |
| Checks | Text patterns and a small brace-counting block reader |
| Page | One static HTML file with an inline script |
| Model | Optional, through a gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/startup-infra-audit
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn infraaudit.api:app --port 8080
```

Open port 8080. Set `LLM_GATEWAY_URL` for model wording.

## Technical details

- **Rules:** 22, covering security, reliability, cost, delivery speed and observability. Order is severity weight divided by effort.
- **Scores:** each area starts at 100 and loses points per open finding, down to 0. So one fix may leave the overall score unchanged.
- **Estimates:** money uses bundled hourly prices times 730 hours. CI minutes assume 120 runs a week.
- **Pins:** the commit ids used to pin actions are made up. A real run would look them up.
- **Privacy:** pasted files are held in server memory, and a new audit that runs in the same session replaces them. A model request sends details of findings, including file names, plus the visitor's address. Do not paste secrets.
- **Limits:** 300 sessions. Size caps apply.
- **Not included:** it does not run Terraform or kubectl, and does not connect to a cloud account.
