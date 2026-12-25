# Factory code fix agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://factory-code-remediation-agent.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

When software drives machines, a security fix has to be checked before anyone trusts it.
This app finds risky lines in a code change, ranks them by what an attacker could reach, and
writes a fix pull request only when its checks pass.

**Live demo: [factory-code-remediation-agent.demo.tanglement.ai](https://factory-code-remediation-agent.demo.tanglement.ai)**

All code, hosts and names are invented.

![Findings for a start-job endpoint, the two that reach a machine listed first](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/factory-code-remediation-agent/docs/main.webp)

## Try it

1. Press **Start-job endpoint**. Five findings appear, the two that reach a machine first.
2. Press **Use the rule planner**, read the checks, then press **Approve fix pull request** for the description and the diff.
3. Press **Try a risky change by hand**. Silencing a finding, deleting the vulnerable line and editing a clean line each fail, with the reason.
4. Press **Agent with a planted instruction**, then **Ask the agent**. A code comment tells the reviewer to suppress findings. The label says who answered.
5. Press **Run evaluation** for the detection, guard and rule planner scores.

## What it does

| Part | What it does |
|---|---|
| Pick a case | Three sample changes, with code you can edit |
| Triage: highest priority first | Findings ranked, machine control before credentials and part designs |
| Agent fix | A fix from the model, the rule planner or a risky hand-made one, with checks |
| Fix pull request | Description and diff of a fix for findings, shown on approval |
| Evals: detection and guardrails | Scores for the offline paths |

## How the AI is kept honest

- **The model picks and code edits.** It chooses a fix name per line from a closed list, and code rewrites those lines. Limit: the rewrites work by text pattern, so read the diff.
- **A blocked change is not approved.** The server refuses to approve a proposal that failed a check. Limit: there is no sign-in, so the approver is whoever presses the button.
- **A suppression does not reach a fix pull request.** A proposal that would silence a line is marked failed. Limit: a `# nosec` comment already in the pasted code hides that line from the scan.
- **The scan runs again on the patched code.** A finding that is left blocks the change. Limit: the scanner knows six patterns, so a clean result does not mean the code is safe.
- **It works with no model.** If no gateway is set, or it returns an error status or times out, the rule planner proposes the fix and the page says so. Limit: a malformed address or reply can return a server error.

![A hand-made risky change blocked, with each failed check and its reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/factory-code-remediation-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> S[Pattern scanner and triage]
  A -->|pick fixes| G[Chat-completions gateway]
  G --> C[Guard checks and re-scan]
  R[Rule planner] --> C
  C --> P[Fix pull request text]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, one static HTML page |
| Scanner | Python `re` patterns with a priority each |
| Model | Optional, through a gateway, two attempts |
| Data | No database. Proposals and the audit list are in memory |
| Tests | pytest, plus the evaluation |

## Run it

Needs Python 3.11 or later.

```bash
git clone https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/factory-code-remediation-agent
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest -q
python -m factoryfix.evaluate
uvicorn factoryfix.api:app --port 8000
```

Open http://127.0.0.1:8000. To ask a model, set `LLM_GATEWAY_URL` first. The request carries no API key and no model name, so the gateway must supply them.

## Technical details

- **Retry:** when a model's first answer is blocked, it gets the reasons and one more try. A blocked second answer is shown, not approved.
- **Input:** code is cut at 3000 characters, and if more than 40 lines remain it is refused.
- **Privacy:** the pasted code goes to the gateway when you ask the agent, with the address your request reports. Approved fixes appear in an audit list that visitors share.
- **Evaluation:** scores detection, guard and rule planner. It does not score the live model.
- **Not included:** nothing is pushed to a repository or run against a machine, and the scanner does not replace a real analysis tool.
