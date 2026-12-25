# Is this agent deployment ready for production?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-arch-review.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team about to put an AI agent into production needs to know what will break first. This app
reads a customer's deployment settings, cluster facts, call notes and request records. It
scores the deployment, writes a fix plan and drafts a corrected settings file.

**Live demo: [agent-arch-review.demo.tanglement.ai](https://agent-arch-review.demo.tanglement.ai)**

All three customers and their records are invented.

![A scored review with findings, owners and the proof each fix needs](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-deployment-architecture-review/docs/main.webp)

## Try it

1. Open the page. The first customer is already analysed, with a score of 80 out of 100.
2. Press **2. Ridgeview: the one that breaks**. The score is 24, the status reads "BLOCKED: not marked ready", and **Failing validation** lists a zone spread the cluster cannot satisfy, with a Terraform fix.
3. Press **3. Meridian: empty retrievals, thin backups**. The status reads "READY", while backups and the second region stay listed as not fixable in the values file.
4. Press **Show current values** to see the file as the customer sent it.
5. Press **4. Show the eval** for precision and recall per check.

## What it does

| Part | What it does |
|---|---|
| Customer | Shows the call notes, the environment and how many request records there are |
| Findings and plan | Scores 20 checks, then lists each failure with an owner, a duration and a test that proves the fix |
| Risks | Lists failed checks with their sources, plus phrases matched in the call notes |
| Values file | Patches the settings, checks the patched file again and marks it ready or blocked |
| Eval | Runs the checks against cases with planted defects |

## How the AI is kept honest

- **Code decides the score and the ready status.** The optional model writes only the summary text. Its text is used only if it contains the score number. Otherwise a computed sentence is shown. The rest of what it writes is not checked, including its length.
- **The patched file is checked, not the intention.** The new settings are written to YAML, read back and run through the same 20 checks. The file is never run through Helm.
- **A blocked file is labelled a draft.** The page still shows its text, under the heading "Draft values.yaml (NOT ready)".
- **Ready has a narrow meaning.** It says no settings check still fails, and each failing agent or request-record check has a release gate. Cluster items such as backups can still be open.
- **The eval has a planted answer key.** Labels come from the defects put into each case. The cases are invented by the same project, so it says nothing about real customers.

![A blocked file with the failing checks, causes and fix proposals](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-deployment-architecture-review/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[20 checks in Python]
  D[Invented customer data] --> R
  R --> P[Plan and patched values]
  P --> R
  A -->|optional summary| G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, pydantic, PyYAML |
| Page | One static HTML file, no build step |
| Data | In memory, defined in code |
| AI | Optional OpenAI-style gateway, set with `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/agent-deployment-architecture-review
./run.sh setup
./run.sh test
./run.sh eval
./run.sh demo
./run.sh serve
```

Then open http://127.0.0.1:8031 in a browser.

## Technical details

- **Checks:** infrastructure (zones, replicas, autoscaling, disruption budget, resources, probes, database, backups, second region), security (secrets, sign-in and roles, TLS), tracing export, and the agent (shared thread state, eval gate, prompt comparison, tool errors, loops, latency, empty retrieval).
- **Secrets:** only entries under `env` whose name contains KEY, TOKEN, SECRET or PASSWORD are treated as secrets. A secret under another name, or elsewhere in the file, passes.
- **Call notes:** risks come from fixed text patterns, so differently worded notes are missed.
- **Model:** with no gateway set, or after an HTTP error status, the computed sentence is shown with a label. A malformed reply can make the request fail.
- **Command line:** the eval and demo commands above print the scores and review the three customers.
- **Not included:** no upload of a real customer's files, no database, no sign-in.
