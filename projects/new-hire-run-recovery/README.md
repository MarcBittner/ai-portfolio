# New Hire Run Recovery

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://new-hire-run-recovery-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

One signed offer has to reach People, Finance, Payroll, IT and Operations before a new colleague
starts. When one system goes silent halfway, somebody orders a second laptop or nobody orders one.
This app runs those steps, recovers when a step fails, and plans again when the offer changes.

**Live demo: [new-hire-run-recovery-demo.tanglement.dev](https://new-hire-run-recovery-demo.tanglement.dev)**

All people, offers and company systems are invented.

![A new hire whose laptop order got no answer](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/new-hire-run-recovery/docs/screenshot.png)

## Try it

1. Tomas Reyes is not ready: the laptop supplier gave no answer. Press **Send it again without looking** and the supplier holds two orders, because the first one did arrive.
2. Press **Run the open steps**. The run asks the supplier first, finds both orders and cancels the extra one.
3. Choose **Ines Falk**. Her offer is above what finance approved, so budget and payroll wait. Press **Approve as finance**, then **Run the open steps**.
4. Press **Load the sample message for Omar Lind**, **Read the message**, then **Use these facts and plan again**. He starts four weeks earlier. Six records change, and a loaner covers the gap, because his laptop has shipped and is the wrong model.
5. Press **Run the open steps**, then **A person has done this** for the returned laptop, and run once more.

## What it does

| Part | What it does |
|---|---|
| What each system needs | The next move for each system, the reason, and the last safe day |
| A message arrived about an offer | Reads your own email or letter into facts, and adds a new hire from a letter |
| Make a system fail | Loses a request, loses an answer, refuses, or stays down |
| What just happened | The calls of the last run, next to the verdict |
| What the systems really hold | The actual records, to check the run |
| Journal of this hire | Each call with its outcome |

## How the AI is kept honest

- **A model reads, code compares.** Each fact comes with the words it was read from. Code checks that those words are in the message and give the same date, amount or laptop. A fact that fails, or two values for the same fact, becomes a question on the screen. A true sentence that the model misses is not noticed.
- **You decide what counts.** The facts are listed next to the current ones, and each can be left out. Reading a message changes no system. If the message names another hire in the list and not the chosen one, the screen asks.
- **The model has no part in the run.** `engine.py` compares what the systems hold with what the offer says and picks the next move by rules.
- **No model, same path.** Without a model, rules read the message and the screen says so. They know common ways to write dates, amounts and withdrawals, and fewer turns of phrase than a model.

![The plan after an offer changed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/new-hire-run-recovery/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser keeps hires, records and journal] -->|one action| A[FastAPI]
  A --> E[engine.py: compare, plan, run]
  E --> S[systems.py: stand-in company systems]
  A --> L[letters.py: message to facts]
  L -->|optional| M[Model address]
  A -->|next state| B
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic |
| Screen | One HTML page and one JavaScript file, no build step |
| Model | An address that speaks the OpenAI chat format, optional |
| Tests | pytest |

## Run it

Needs Python 3.11.

```bash
cd projects/new-hire-run-recovery
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn hirerun.main:app --port 8080
```

To let a model read the messages, set `LLM_GATEWAY_URL` before the last command. `LLM_API_KEY` and `LLM_MODEL` are optional.

## Technical details

- **Recovery rule:** the run notes a call before it makes it. A call without an answer stays unknown until the system is asked what it holds under our reference. Only then is it sent, changed or cancelled.
- **Order:** an account needs a people record, and app access needs an account. A withdrawn offer is undone in the reverse order.
- **Money:** a finance approval counts for one exact salary. A new amount above the approved one waits again.
- **Dates:** laptops ship after 3 working days and arrive after 7. Payroll closes 5 working days before a payday. Public holidays are not known.
- **State:** the server keeps nothing between requests, so a restart loses nothing and visitors do not see each other. Each browser tab holds its own copy.
- **Privacy:** a pasted message goes to the server, and to the model address if one is set, with a random number for the page visit. Names are not masked.
- **Limits:** 20 hires, 5,000 characters for a message, and four roles with an app list.
- **Tests:** dates were counted by hand on a calendar. They cover lost requests, lost answers, refusals, a system that stays down, double orders, withdrawal during an unknown order, a denied withdrawal, pay by the hour, and model values that do not match their words.
- **Not included:** connections to real company systems, sign-in, and parallel runs. The systems here are small stand-ins inside the same app.
