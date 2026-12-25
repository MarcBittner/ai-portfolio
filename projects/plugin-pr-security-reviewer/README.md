# A security check for plugin code changes

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://plugin-pr-security-reviewer.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Someone adds a plugin to a medical records system, and one careless line can expose patient
data. This app flags such lines in a proposed code change, suggests fixes, checks
the result and waits for a person to approve it.

**Live demo: [plugin-pr-security-reviewer.demo.tanglement.ai](https://plugin-pr-security-reviewer.demo.tanglement.ai)**

All code, hosts and names are invented.

![Findings in a sample code change](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/plugin-pr-security-reviewer/docs/main.webp)

## Try it

1. Press **Five defects in one plugin**. Each flagged line is listed with its rule and why it matters.
2. Press **Ask the model**. Each check passes or fails.
3. Press **Use the rule planner**, then **Approve**. The patched code appears.
4. Press **Try a risky change by hand**. It is blocked: it silences one finding and deletes a flagged line.
5. Press **Clean pull request**, which raises nothing, then **Run evaluation**.

## What it does

| Part | What it does |
|---|---|
| Cases | Three sample changes, editable. Text past 3,000 characters is cut, then more than 40 lines are refused |
| Findings | Line, rule and reason |
| Proposed change | Fixes from the model or the rules, or a fixed hand-made set written for the first sample |
| Checks | Fix fits the rule, findings covered, re-scan, other lines untouched |
| Approved output | The patched code and a short audit log |
| Evaluation | Fixed cases for the scanner, the checks and the rule planner |

## How the AI is kept honest

- **The model picks fixes, code edits the lines.** It returns a line number and a fix name from a fixed list of seven. Code templates make the change.
- **Silencing is blocked.** A proposed fix that adds a `# nosec` comment or deletes a flagged line fails a check. A `# nosec` already in the submitted code does make the scanner skip that line.
- **The model gets at most two tries.** After a blocked answer, the second try is told what failed. A change shown as blocked cannot be approved.
- **A fix is checked against the other lines.** The checks compare the lines that have no fix, before and after. Unusual line break characters come out as ordinary ones.

![A risky change blocked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/plugin-pr-security-reviewer/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> K[Propose and judge]
  K --> S[Scanner and checks]
  K --> G[Model gateway]
  A --> M[(Proposals and audit in memory)]
  A --> V[Offline evaluation] --> K
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Uvicorn, Pydantic |
| Scanner | Five regular expressions |
| Page | One static HTML file |
| Model | Optional, through a chat completions gateway |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/plugin-pr-security-reviewer
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m plugsec.evaluate
uvicorn plugsec.api:app --port 8080
```

Open http://127.0.0.1:8080. Set `LLM_GATEWAY_URL` to use a model.

## Technical details

- **Rules:** SQL built from input, patient identifiers in logs, a committed key or password, a route with authentication off, and patient data sent over plain HTTP.
- **Limits of the scanner:** it reads one line at a time and matches only certain shapes. Code split over lines or written another way can pass. A line with two findings gets one fix, which may not clear both. The HTTP rule covers post and put calls of the `requests` library.
- **Limits of the fixes:** a clean re-scan means no rule fires. It does not show that the patched code runs or is safe.
- **Model fallback:** without a gateway, the rule planner answers and the page says so. Some broken replies cause a server error.
- **Storage:** the last 200 proposals are held in memory and lost on restart. There is no sign-in.
- **Privacy:** in model mode the submitted code goes to the gateway.
- **Evaluation:** `python -m plugsec.evaluate` exits non-zero if a case fails. It does not score a model.
