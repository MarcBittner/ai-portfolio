# Security Operations Detection Tuning Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://secops-detection-tuning-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A security team writes alerts to catch attackers, and many of them also fire on ordinary work. This desk
drafts an alert from a plain description of an attack, replays a day of logs against it, shows how often it
was right, tunes it and asks a person to approve it before a trial run.

**Live demo: [secops-detection-tuning-desk-demo.tanglement.dev](https://secops-detection-tuning-desk-demo.tanglement.dev)**

All accounts, addresses, events and records are invented. The setting is a cloud platform that stores
regulated life sciences data.

![Backtest of a first-draft rule: precision, recall and each alert labelled attack or decoy](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/secops-detection-tuning-desk/docs/backtest.webp)

## Try it

1. The page opens on **Credential stuffing** with a rule already drafted. Press **Backtest**. You see precision, recall, alerts per day, the decoys that fired and the slow attack the rule missed.
2. Press **Triage** on any alert. You see the facts taken from the events, a priority and a three-step response playbook.
3. Press **Tune**. The desk lists the edit it made and compares the rule before and after on a different day of logs.
4. Press **Propose shadow deploy**, then **Approve**, then **Run shadow deploy**. The **Audit and ops** tab records each step.
5. In **Load a bad rule...** choose **Too noisy**, then propose, approve and run it. The daily alert cap switches it off.

## Screens

| Screen | What it does |
|---|---|
| Workbench | Pick a threat, draft, edit, backtest, triage, tune and propose a rule |
| Coverage | Which of the six threats has a detection in this session, with its scores on the second day |
| Eval | Tunes each threat on three days and scores it on three other days |
| Audit and ops | Log of proposals, approvals, refusals and shutoffs, with counters |

## How the AI is kept honest

- **The model writes a rule as data, and code checks it.** Fields, operators and limits are validated and values are passed to SQL as parameters. The check covers the shape of a rule, not whether it is a good idea.
- **A draft has to work before it is shown.** A model rule that finds no incident or raises over 25 alerts a day is replaced by a labelled template. This is tested against invented logs only.
- **Scores come from an answer key that rules are refused.** Rules that name the key columns or the request content are rejected. The key exists because the attacks were planted.
- **A summary with a number that is not in the facts is dropped.** The check compares numbers only, so a wrong sentence without numbers would pass it.
- **Containment waits for a person.** The playbook is text to follow. The desk does not block or disable accounts.

![Tuning result with the scores before and after on a second day of logs](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/secops-detection-tuning-desk/docs/tune.webp)

## Architecture

```mermaid
flowchart LR
  T[Threat description] --> D[Draft: model or template]
  D --> V[Validate rule]
  V --> S[(SQLite replay of one day)]
  S --> B[Backtest against answer key]
  B --> U[Tune, then score a second day]
  U --> P[Propose and approve]
  P --> H[Shadow run or cap shutoff]
  S --> R[Alert facts and playbook]
```

## Stack

| Part | Used for |
|---|---|
| Python 3.11, FastAPI | API and the single page |
| SQLite in memory | Invented logs from sign-in, API gateway, cloud audit, Kubernetes audit and database audit |
| Chat model behind an OpenAI-style gateway | Rule drafts and two-sentence alert summaries, both optional |
| pytest, ruff | Tests and lint |

## Run it

Needs Docker, or Python 3.11.

```
docker build -t secops-detection-tuning-desk .
docker run -p 8080:8080 -e PORT=8080 secops-detection-tuning-desk
```

Without Docker: `pip install -e ".[dev]"`, then `uvicorn detlab.api:app`, `pytest -q` and `python -m detlab.evaluate`.
To use a model, set `LLM_GATEWAY_URL`. Without it the desk uses its templates and says so.

## Technical details

- **Data.** About 4,800 events a day, rebuilt from a seed at start. Six threats with planted incidents, mixed with look-alikes such as a shared office address with many failed sign-ins and a nightly backup.
- **Rule limits.** Windows from 60 to 86,400 seconds. A shadow run over 25 alerts a day is switched off.
- **Tuning.** A greedy search that may exclude a network type or role, require distinct accounts or a byte total, widen the window or raise the count. It does not build per-address or per-account allow lists.
- **Eval results.** Recall 0.947 before and after tuning, mean precision 0.442 to 0.983, alerts per day across six detections 51.1 to 19.3. The missed case is the slow sign-in attack. The data and the detections share an author, so this does not show coverage of attacks nobody planned for.
- **Privacy and state.** No real data. Proposals and the audit log sit in memory and reset on restart.
- **Not included.** Correlation across log sources, per-user baselines, a real SIEM or SOAR connection, and live containment. The small fallback model is slow and its drafts are often refused.
