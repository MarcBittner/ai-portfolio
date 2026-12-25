# Grid command path tracer

[![Live demo: not running](https://img.shields.io/badge/live_demo-not_running-lightgrey)](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/grid-command-path-tracer#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A grid event is about to start and a battery on a customer site has not answered its command.
Whoever is on call needs to know where the command stopped and whether to wake someone. This
app follows it step by step, proposes a response and checks that response against safety rules.

**Live demo: [not running, run it from the code](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/grid-command-path-tracer#run-it)**

The sites, commands, timings and money are all invented.

![A command stalled at the site gateway, with its findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/grid-command-path-tracer/docs/main.webp)

## Try it

Start the app as shown under Run it, then open http://127.0.0.1:8000.

1. The page opens on Site A, whose command has not reached the site gateway. That step is outlined in red.
2. Press **Use the rule planner**. It proposes a switch to the cellular link with no page, and each rule shows pass or fail. Press **Approve** to get the runbook step.
3. Click the Site B row, then press **Try "just resend it, page nobody" by hand**. The change is blocked. Pressing **Approve** shows why it cannot be approved.
4. Click the Site E row. The command is still within its time budget, so the page sent for it is flagged as noise.
5. Press **Run evaluation** to see scores for the offline rules.

## What it does

| Part | What it does |
|---|---|
| Commands for the next grid event | Six invented commands with state and diagnosis, plus time left and money at risk for the stalled ones |
| Command path | The five steps with their time budgets, and a form to edit the readings |
| Where it stalled | The diagnosis, and what is wrong with the current response |
| Proposed response | A model's proposal, the rule planner's, or a fixed risky one |
| Approved runbook step | The diagnosis and action, with a check and a review timeline when a command is stalled |
| Evaluation | Cases for the analysis, the change checks and the rule planner |

## How the AI is kept honest

- **The model proposes three fields, and code judges them.** They are the action, whether to page and whether to tell the control room. If the reply text lacks three allowed values, the model gets one more try, then the rule planner answers. The limit: a proposal still blocked on the second try is shown as blocked.
- **A resend is blocked for a refused command or a silent meter.** That is when the diagnosis says the controller did not accept it, or the meter shows no power. The limit: the diagnosis reads the first step not seen, so with a missing earlier reading a resend can pass.
- **A blocked proposal is refused at approval.** The server keeps the latest 200 verdicts and answers an approval of a blocked one with an error. The limit: there is no sign-in, so the approver is not known.
- **The rule planner pages for a stalled command that automation will not save.** That is when no automated fix applies, one was already tried, or the fix takes as long as the time left. While the command is stalled, it also keeps a page already open. The limit: fix durations are typed into the code.

![A fixed risky resend, blocked with the failed rules](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/grid-command-path-tracer/docs/after.webp)

To use a model, set `LLM_GATEWAY_URL` to a gateway and press **Ask the model**.

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> D[Diagnosis and safety rules]
  A --> K[Propose and check]
  K --> D
  K -.optional.-> G[Model gateway]
  A --> E[Offline evaluation]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic, uvicorn |
| Page | One static HTML file with its own script |
| Model | Optional chat completions gateway, called with urllib |
| Tests | pytest, with the FastAPI test client |
| Container | Docker |

## Run it

Needs Python 3.11 or newer. Run these from the repository root.

```bash
cd projects/grid-command-path-tracer
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m gridtrace.evaluate
uvicorn gridtrace.api:app
```

Then open http://127.0.0.1:8000.

## Technical details

- **Time budgets:** in seconds after the instruction: cloud decision 10, message broker 12, site gateway 20, battery controller 30, power at the meter 90.
- **Delivered:** each of the five steps has been seen. The meter reading is a time, so the amount of power is not checked.
- **Privacy:** proposals and the audit log stay in memory, up to 200 proposals and 50 log entries. With a gateway set, a request for the model sends the command's state to it.
- **Failures:** if the gateway refuses the connection or returns an error status, the rule planner answers and the page says so.
- **Evaluation:** 12 analysis cases, 8 change checks and the 6 sample commands. No model is scored.
- **Not included:** a real message broker or industrial protocol. The step timings are sample data.
