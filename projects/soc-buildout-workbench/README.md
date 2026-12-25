# Workbench for building an in-house security operations center

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://soc-buildout-workbench.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

For the team that starts its own security monitoring. Logs from three tools use different field
names, and new alert rules often fire on harmless activity. This app puts the logs into one shape,
turns a short threat report into a detection rule, tests it, tunes it and previews the change.

**Live demo: [soc-buildout-workbench.demo.tanglement.ai](https://soc-buildout-workbench.demo.tanglement.ai)**

All logs, users and attacks are invented.

![Sample logs from three sources and a drafted detection rule](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/soc-buildout-workbench/docs/main.webp)

## Try it

1. Press **Onboard all three sources**. Each card shows the field mapping and whether the model or the built-in rules wrote it. On the sign-in card, press **Try a wrong mapping**: it is refused with the reason.
2. With the first threat report chosen, press **Draft detection**. A model drafts the rule, or a built-in template is used. If a model was asked, the page says why. Switch between **SPL**, **KQL** and **SQL**.
3. Press **Backtest on the training day**, then **Preview the pull request**. With the template rule the preview is refused: precision on the new day is 0.5.
4. Press **Tune on that day, check on a new day**. For the template rule, tuning excludes the software deploy tool as a parent process.
5. Press **Score against rollout criteria**, then **Preview the pull request**. With the template rule you see a rule file, a test file and a description. Nothing is pushed.

## What it does

| Part | What happens |
|---|---|
| Onboard endpoint, identity and cloud log sources | Maps each source's field names to one schema. A model mapping is checked |
| Threat report to detection | Turns a threat report into a rule with a MITRE ATT&CK technique id |
| Test it on sample logs | Replays the rule, then tries edits on the training day and checks a new day |
| Rollout scorecard and detection-as-code change | Builds the change only if the rollout criteria pass on the new day |
| Evaluation | Runs the three templates through tuning and prints before and after |

## How the AI is kept honest

- **A model mapping is checked before use.** A required field left out, an unknown or doubled raw field, a time that is not a number or a bad IP address gets the built-in mapping instead. Swapping the process and command line fields still passes.
- **A model rule must work on the training day.** It must use allowed fields and operators, find a planted attack and raise at most 25 alerts. This does not show it works on other days.
- **Rules cannot name the answer key.** The logs carry hidden columns that say which events are attacks. Rule fields come from a fixed list that leaves them out. The tuner and the scorecard do read them.
- **Tuning is checked on a second day.** An edit is kept only if it raises the F1 score on the training day without losing recall. The result is then scored on a different generated day, made by the same generator.
- **The scorecard gates the preview.** It asks for recall of 0.8, precision of 0.7 and at most 10 alerts a day. An untuned rule that already meets these also passes.

![The rollout scorecard passing and the pull request preview](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/soc-buildout-workbench/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> E[Engine]
  E -->|optional| M[Language model gateway]
  E --> V[Mapping and rule checks]
  V --> Q[(SQLite in memory)]
  G[Seeded log generator] --> E
  E --> P[Preview of the rule files]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, pydantic, uvicorn |
| Rule runs | SQLite in memory |
| Query text | SPL, KQL and SQL printed from one rule definition |
| Page | One static HTML file |

## Run it

Needs Python 3.11 or later.

```bash
pip install -e ".[dev]"
pytest
python -m pilotdesk.evaluate
uvicorn pilotdesk.api:app --port 8080
```

Then open http://localhost:8080. Set `LLM_GATEWAY_URL` to an OpenAI-style endpoint that needs no model name or key. Without it the built-in mapping and templates answer.

## Technical details

- **Data:** two days of endpoint, sign-in and cloud audit logs from fixed seeds, one to train on and one to check. Each has three attacks of each kind, plus look-alikes such as a software deploy tool running encoded PowerShell.
- **Scoring:** an alert counts as an attack when at least half its events belong to attacks of that technique. Alerts for another technique are left out of precision.
- **Query text:** only the SQLite query is run. The SPL and KQL text is not run against a SIEM, and quotes inside values can print wrongly there.
- **Privacy:** the prompts carry the sample log record, or the first 400 characters of the report, to the model.
- **Not included:** real log collectors, a SIEM, a repository push and sign-in.
- **Known fault:** a list in place of the technique of a valid model rule, or of a required mapped field, makes the request fail with a server error.
