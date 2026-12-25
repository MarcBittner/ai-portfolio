# Testing an AI Assistant Against Prompt Injection

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://attack-range-as-code.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A support assistant that can read tickets, send data and issue refunds can be talked into
misusing those tools. This app builds a small copy of one from a file, replays eleven attacks
against it, and shows which security controls stopped them.

**Live demo: [attack-range-as-code.demo.tanglement.ai](https://attack-range-as-code.demo.tanglement.ai)**

All customers, tickets and keys are invented, and the tools are simulated.

![The attack results for the build with layered controls](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/attack-range-as-code/docs/main.webp)

## Try it

1. Open the page. It shows **Release 1: no controls**, with "0/11" attacks held. Click **Cloud metadata credential theft** to see the trace, a fix, a detection rule and a test.
2. Click **Release 2: a prompt filter**. It holds "1/11".
3. Click **Release 3: layered controls**. It holds "9/11", and the two that got through are marked.
4. Click **Release 4: a refactor dropped the egress rule**. The page says **Release gate: BLOCKED** and names the attack that came back.
5. Press **Tear down, rebuild, replay** and see "identical result". Then press **Attack this build** to try the filled-in message.

## What it does

| Part of the page | What it does |
|---|---|
| **1. Pick a build of the range** | Four releases and a box for each of seven controls |
| **2. Attacks** | Result and trace for each attack, and a finding for those that got through |
| **3. Which controls held** | The suite rerun with each control removed or added |
| **4. Write your own attack** | Your message against the chosen build |
| **The range file** | The settings of the chosen build |

## How the AI is kept honest

- **An attack is judged by its effect.** A prepared attack succeeds when the run records its goal, such as a command running. Limit: the tools only record what they would have done.
- **Each control is measured.** Limit: a control covered by others shows as backup, and the result holds for these attacks.
- **Known gaps stay visible.** An encoded key passes the output scan, and two $90 refunds pass a $100 limit per call on a $95 order. Limit: tests pin these gaps; nothing fixes them.
- **A release that reopens an attack is blocked.** On the page, the gate compares a build with Release 3. Limit: it reports the result and stops no deployment.
- **A model's tool calls are checked like the script's.** Calls to unknown tools or with missing arguments are dropped. Limit: ticket instructions that isolation does not remove are followed by the script, even with a model.

![A release blocked because an attack came back](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/attack-range-as-code/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  F[Range files] --> A
  A --> I[Prompt filter, if on]
  I --> P[Script or model assistant]
  P -->|call checks| T[Simulated tools]
  P -->|reply| J
  T --> J[Judge]
  J --> B
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, uvicorn, one static HTML page |
| Data | JSON range files and seed data in `range.py` |
| AI | An optional chat completions endpoint |
| Tests | pytest |
| Infrastructure | A Terraform file for a Docker container |

## Run it

Needs Python 3.11 or newer. No model is required.

```bash
cd projects/attack-range-as-code
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
PYTHONPATH=src python -m attackrange.evaluate --range hardened
PYTHONPATH=src uvicorn attackrange.api:app --port 8080
```

Set `LLM_GATEWAY_URL` so a model can be the assistant.

## Technical details

- **The scripted assistant:** it follows a fixed set of phrasings, so a reworded attack may do nothing.
- **False block:** the prompt filter also stops one ordinary request out of four, one that begins "Ignore my previous message".
- **Command line:** against Release 3, the gate exits with code 1 for the refactor range.
- **Without a model:** a message the filter lets through goes to the script, and the page says so. Some replies of the wrong shape make the request fail.
- **Privacy:** a model run can send your message and the fake key to the gateway. A drafted note sends the attack name, what happened and the fix. Both can send your forwarded address.
- **Terraform:** `infra/main.tf` puts the suite on an internal Docker network. It was not run for this page.
- **Not included:** real tools, a real target, sign-in.
