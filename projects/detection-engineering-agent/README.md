# Detection Engineering Workbench

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://detection-engineering-agent.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A security team writes rules that raise an alert when an attack appears in the logs. A new
rule can miss the attack or wake people for nothing. This app tries a rule on a day of logs
with known attacks in it, before it is allowed to run.

**Live demo: [detection-engineering-agent.demo.tanglement.ai](https://detection-engineering-agent.demo.tanglement.ai)**

The logs, the attacks and the answer key are all synthetic.

![A backtest showing precision, recall, the decoys that fired and the alerts](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/detection-engineering-agent/docs/main.webp)

## Try it

1. The page opens on credential stuffing with a rule from a written template. Untick **a language model drafts the rule**, then press **Backtest**. Precision is 0.385, recall 0.75, and one slow attack is missed.
2. Press **Triage** on an alert for its facts, a priority and a three-step response list.
3. Press **Tune**. The search adds an edit and scores the rule on a different day, where precision rises from 0.429 to 0.75.
4. Press **Propose shadow deploy**, **Approve**, then **Run shadow deploy**. The proposal reads "shadow". Nobody is paged and no alert is stored.
5. Under **Load a bad rule...** choose the "Too noisy" rule, then propose, approve and run it. It is switched off at 350 alerts a day.

## Screens

| Screen | What it does |
|---|---|
| Workbench | Draft, backtest, triage, tune, propose and deploy one rule |
| Coverage | Where each threat's detection stands |
| Eval | Tunes each threat on three days and scores it on three others |
| Audit and ops | A list of recent actions, and counters |

## How the AI is kept honest

- **A model's rule is checked before it runs.** Fields and operators come from a fixed list, and filter values and count thresholds are passed to SQL as parameters. A rule that fails is replaced by the written template, with the reason. A rule that passes can still be weak, and some malformed replies make the draft fail.
- **A rule cannot read the answer key.** The checks refuse the columns that hold it, and the request-content column too. The score is worked out from that key. The logs and the template rules share an author, so this is not proof against an unforeseen attack.
- **A noisy rule is stopped at deploy.** If it raises more than 25 alerts on the held-out day, the shadow deploy is marked killed. This is one check at deploy time, not a running monitor.
- **The tuner never names an address or account to exclude.** It excludes by network type or role, though one such exclusion can remove a single account.
- **Numbers in triage wording are checked only loosely.** Digits inside an address or account name can count as found, and spelled-out numbers are not checked.

![A proposal switched off because it would raise too many alerts](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/detection-engineering-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[HTML page] --> A[FastAPI app]
  A --> D[Draft and rule checks]
  D -.-> M[Model endpoint]
  D --> Q[(Telemetry in SQLite)]
  A --> T[Tune, triage and deploy]
  T -.-> M
  T --> Q
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, uvicorn |
| Data | SQLite in memory, rebuilt from a seed |
| AI | A `/v1/chat/completions` endpoint set in `LLM_GATEWAY_URL`; the code names no model |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/detection-engineering-agent
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m detlab.evaluate
export LLM_GATEWAY_URL=      # optional: address of the model service
uvicorn detlab.api:app --port 8080
```

Then open port 8080.

## Technical details

- **Logs:** about 4800 events a day from sign-in, API gateway, cloud audit, Kubernetes audit and database audit sources, with six kinds of attack and look-alike harmless activity.
- **Rule:** filters (optional in some cases), a grouping field, a time window from 60 to 86400 seconds and a minimum count, with optional distinct-value and byte-sum minimums.
- **Eval result:** after tuning, mean precision goes from 0.442 to 0.983 and recall stays at 0.947. Alerts per day go from 51.1 to 19.3.
- **State:** proposals and the audit log are in memory, shared by visitors and lost on restart.
- **Limits:** rules read one log source each. There is no sequence matching and no per-entity baseline.
- **Not included:** sign-in, real log feeds, paging.
