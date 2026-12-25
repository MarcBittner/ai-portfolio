# SIEM pilot workbench

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://siem-pilot-workbench.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A team trialing a security monitoring product has raw logs from three tools and a written threat
report, and needs to show that the product can catch the attack. This app walks that first week:
map the logs, draft a detection, test it, score it and preview the pull request that would ship it.

**Live demo: [siem-pilot-workbench.demo.tanglement.ai](https://siem-pilot-workbench.demo.tanglement.ai)**

All logs, users and hosts are invented.

![Log sources onboarded and a detection drafted from a threat report](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/siem-pilot-workbench/docs/main.webp)

## Try it

1. Clear the box **Ask the model for the mapping**, then press **Onboard all three sources**. Each source shows its field mapping and a normalized event.
2. Under one of the sources, press **Try a wrong mapping**. The mapping is refused and the reason is shown.
3. Keep the first threat report and press **Draft detection**, then **Preview the pull request**. It is refused: on the new day, precision is 0.5 against a target of 0.7.
4. Press **Tune on that day, check on a new day**. One edit is kept, which excludes a software deployment tool as parent process.
5. Press **Preview the pull request** again. You get a branch name, a detection file, a test file and a description. Nothing is pushed.

## What it does

The app is one page with five numbered parts.

- **Onboard the customer's log sources.** Maps endpoint, sign-in and cloud audit fields to one schema.
- **Threat report to detection.** Turns one of three reports, or your edit of one (up to 500 characters), into a rule shown as SPL, KQL, SQL and JSON.
- **Test it on sample logs.** Runs the rule on the training day, or tunes it and checks it on a second day.
- **Pilot scorecard and pull request.** Scores the rule against the pilot criteria and shows the pull request files.
- **Evaluation.** Runs the three built-in detections and shows before and after.

## How the AI is kept honest

A model can propose the field mappings and the rule. Code checks them.

- **A proposed mapping is checked against a real sample record.** Each required field must point at a raw field that exists, no raw field may be used twice, the timestamp must be a number and the source address must be an IP address. A model mapping refused by these checks is replaced by one from a synonym table; a wrong mapping you try yourself is only refused. The limit: the checks do not tell whether a user or action field points at the right column.
- **A drafted rule has to work on the training day.** It must use the allowed fields and operators, name the report's ATT&CK technique, find at least one planted attack and raise at most 25 alerts. A rule refused for one of these reasons is swapped for a built-in template and the page says so. Some badly shaped model replies cause a server error instead.
- **The pull request preview waits for the scorecard.** Recall must be at least 0.8, precision at least 0.7 and alerts at most 10 on the second day. The data is generated, so this is not evidence about real traffic.
- **Tuning is limited in what it can exclude.** It can exclude a parent process, a network type or self-targeting, require more distinct users, or raise the count. It does not build lists of users or addresses to ignore.

![The scorecard passing and the pull request preview](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/siem-pilot-workbench/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[One static page] --> A[FastAPI app]
  A --> N[Mapping checks and normalizer]
  N --> S[(SQLite in memory, per session)]
  A --> R[Rule checks, backtest and tuning]
  R --> S
  A -.->|optional| G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file |
| Data | SQLite in memory, built from a seeded generator |
| AI | Optional model behind a model gateway |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. From the project folder:

```bash
pip install -e ".[dev]"
pytest -q
python -m pilotdesk.evaluate
uvicorn pilotdesk.api:app
```

Then open http://127.0.0.1:8000. To use a model, set `LLM_GATEWAY_URL` before the last command. Without it the built-in mappings and templates answer.

## Technical details

- **Privacy:** all data is generated. If a gateway is set, the app sends it one sample log record per source, the threat report text (first 400 characters) and the client address as a visitor id.
- **Sessions:** kept in memory, at most 200. A restart clears them.
- **Rules:** a rule groups events into fixed time windows by user, host or source address. The SPL, KQL and SQL on screen are printed for reading; the backtest runs its own parameterized SQLite query built from the same rule.
- **Scoring:** an alert counts as an attack alert when at least half of its events belong to a planted attack of that technique.
- **Limits:** single-source threshold rules only, with no sequences and no per-user baselines. The evaluation data and the templates were written together, so it does not show coverage of unforeseen attacks.
- **Tests:** they cover the mapping checks, rule checks, backtest counts, tuning, the pull request gate and the model fallbacks with a stubbed gateway.
