# An on-call helper that shows which change broke a data pipeline

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://mfg-pipeline-sre-copilot.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

When a factory's data pipeline starts failing, the person on call has to find out what changed.
This app reads the alert and its evidence, names the likely cause and the change behind it, and
proposes steps that a person approves as a dry run.

**Live demo: [mfg-pipeline-sre-copilot.demo.tanglement.ai](https://mfg-pipeline-sre-copilot.demo.tanglement.ai)**

The incidents, services and logs are invented.

![An analyzed incident with the blamed change and proposed steps](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/mfg-pipeline-sre-copilot/docs/main.webp)

## Try it

1. Under "Pick an incident", press the first one: pods restarting after a memory-limit change.
2. Press **Analyze (deterministic)**. You see the cause, the blamed change, why the other changes were not blamed, and the proposed steps.
3. Press **Ask the model to narrate**. A model is asked for a short summary. If the check refuses the summary or the gateway returns an error, the page says why and keeps the built-in text.
4. Press **Approve (dry run)** on a step. Then type `kubectl delete namespace prod` in the box below and press **Submit to the gate**. It is blocked.
5. Pick the TLS handshake incident and analyze it: no change is blamed. Pick the brief latency blip: no cause is named and the alert says no page.

## What it does

| Part | What it does |
|---|---|
| Pick an incident | Buttons for four guided incidents and a list of 12 |
| Alert and error budget | Burn rates over four windows and whether to page |
| Before the model sees it | Counts of masking matches by type |
| Evidence | Numbered changes, events, logs and metrics |
| Analyze | Cause, change table, proposed steps, timeline and a postmortem draft |
| Audit trail | Approved, blocked and waiting commands |
| Eval | Scores on the 12 labelled incidents |

## How the AI is kept honest

- **Code finds the cause.** Text patterns pick the cause; a tie or no match means no cause. Code also computes severity and the postmortem draft. Limit: the patterns cover five kinds of failure.
- **A change is blamed only when three things agree.** It happened within 60 minutes before the alert, on the same cluster, and is the kind that fits the cause. Limit: an expired certificate is treated as having no change behind it.
- **A summary must cite evidence that exists.** It needs at least one id written like [e5], and each id of that form must exist, or the built-in text is shown with the reason. Limit: other ways of writing an id are not checked, nor whether the cited lines support what is said.
- **Commands pass a gate and are not run.** The gate has a list of allowed command shapes and blocked words, and approval records a dry run. Limit: it matches text, so it is not a complete safety check.
- **Some secrets are masked before display and before the model.** Patterns cover common forms of JSON web tokens, AWS access keys, password, secret, token and API key fields, and email addresses. Limit: other forms pass through, including longer field names such as db_password.

![The masked evidence that the model receives](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/mfg-pipeline-sre-copilot/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI]
  A --> R[Mask secrets]
  R --> C[Classify, correlate, burn rate]
  R --> M[Model gateway, optional]
  M --> V[Citation check and command gate]
  A --> G[Command gate and audit list]
```

## Stack

| Layer | Choice |
|---|---|
| Service | Python, FastAPI, Uvicorn, Pydantic |
| Page | One static HTML page with its own script |
| Model | A chat-completions gateway, set with `LLM_GATEWAY_URL` |
| Data | Incidents written in code, audit list in memory |
| Tests | pytest, ruff and the eval gate |

## Run it

Needs Python 3.11 or later with `venv`.

```bash
./run.sh setup
./run.sh test
export PYTHON=$PWD/.venv/bin/python
./run.sh eval
# export LLM_GATEWAY_URL=http://your-gateway   (optional)
./run.sh serve               # http://127.0.0.1:8040
```

Without a gateway, **Ask the model to narrate** is disabled.

## Technical details

- **Paging rule:** burn rates are compared after rounding to one decimal. Page when the error budget burns at 14.4 times the normal rate or more over both 1 hour and 5 minutes, or at 6 times over both 6 hours and 30 minutes. A ticket needs 3 times over both 1 hour and 5 minutes.
- **Model steps:** a command the model suggests is added only if the summary is accepted and the gate allows it.
- **Second approver:** an allowed `terraform apply` command waits until a second name is typed. The name is not checked.
- **Eval:** the check fails when cause or change accuracy drops below the stored baseline, or a decoy change is blamed. The incidents come from the same templates the patterns were written for, so a full score shows nothing about real clusters.
- **Gateway replies:** some unexpected or broken replies give an error instead of the built-in text.
- **Not included:** reading a live cluster, metrics system or Terraform state; sign-in; running any command.
