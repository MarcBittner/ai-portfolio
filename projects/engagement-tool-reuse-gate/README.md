# Engagement Tool Reuse Gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://engagement-tool-reuse-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Consulting teams build the same AI workflow again for each project, because the first one still carries
a client's names, figures and interview quotes. This app finds what leads back to that client, turns it
into inputs the next team fills in, and says when the workflow may be shared.

**Live demo: [engagement-tool-reuse-gate-demo.tanglement.dev](https://engagement-tool-reuse-gate-demo.tanglement.dev)**

All clients, people, figures and companies are invented.

![A store workflow with nine places that lead back to the client](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/engagement-tool-reuse-gate/docs/screenshot.png)

## Try it

1. Open the page. The first workflow says **Do not share it yet**: 9 places lead back to the client. One is a margin of 18.2%, which is the client's EBITDA divided by its revenue.
2. Press **Replace with inputs**, then **Replace the quote**. The names, figures and the quote become inputs such as `{{client_name}}`.
3. No name is left, yet the description still fits 1 of 123 companies. Press **Widen the description**. It gives up the ownership and the number of sites, and now 5 companies fit.
4. Press **Ask AI for a second look**. It marks a sentence about the only chain with its own distribution center. Press **Cut the sentence**.
5. Type who approved it and the date under **Approval by the client partner** and press **Record approval**. The verdict is **Ready for the firm toolkit**. Press **Fill in** to see the text for another client.

## What it does

| Part | What it does |
|---|---|
| Rebuilds, by hours spent | Three sample workflows. The team counts and hours are typed in, not measured |
| Engagement sheet | The client's names, facts, restricted sources and the contract terms for reuse |
| Names and figures | Marks names in other spellings, rounded figures, and figures worked out from two facts |
| Widen the description | Drops the fewest clues until at least 5 companies fit, and lists the companies it counts |
| Second look | A model, or a short list of rules, looks for hints that are on no list |
| Fill it in for another client | Shows the text the next team would run and what it still asks for |
| Your own workflow | Takes your own text and sheet |

## How the AI is kept honest

- **The model gets the text after cleaning.** Names, figures and quotes that the sheet lists are replaced first. **What was read** shows the exact text. A client detail missing from the sheet still goes to the model.
- **Code checks each phrase the model marks.** A phrase that is not in the text word for word is dropped. The reason beside it is the model's own and is not checked.
- **The model cannot approve.** It can only add marks. Rules in code set the verdict, and a contract that forbids reuse stops the workflow however clean it is.
- **An edit cancels the approval.** The approval belongs to the text it was given for, so **Undo** brings it back with that text. Typing also asks for a new second look.
- **It works without a model.** A short list of rules reads the text instead, and the page says so. The rules know only three kinds of hint.

![The clean workflow, ready to share, filled in for another client](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/engagement-tool-reuse-gate/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  W[Workflow text] --> S[Scan in FastAPI]
  E[Engagement sheet] --> S
  C[List of 123 companies] --> S
  S --> V[Verdict and next step]
  V -->|replace, widen, cut| W
  S -->|names and figures taken out| M[Model behind LLM_GATEWAY_URL]
  M -->|phrases, checked by code| V
  V -->|ready| F[Fill in for another client]
```

## Stack

| Layer | Choice |
|---|---|
| Server and rules | Python 3.11, FastAPI, Pydantic |
| Page | HTML, CSS and JavaScript without a build step |
| Model | An OpenAI-compatible address in `LLM_GATEWAY_URL`, called with httpx, optional |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/engagement-tool-reuse-gate
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn reusegate.main:app --port 8080
```

## Technical details

- **Figures:** compared at the precision they are written with, so $381m matches a fact of $381.3m. With one or two digits, a match is a question you may keep with a reason, and the verdict says so. Figures worked out from two facts need three digits.
- **Quotes:** 8 words in a row from a restricted source count as a copy. A reworded quote is not found, and a shorter source is refused.
- **Description:** sector, region, ownership and number of sites are read in English and counted against `market.csv`. A size fits within 15%. If the text names two regions, only the first counts. A sector outside the list is not counted.
- **Privacy:** the page sends your text to the server for each check. The server does not store it. It asks the model at most 120 times an hour and sends no key and no model name.
- **Approval:** a note in the browser tab, not a signature.
- **Tests:** names, figures and company counts are checked against cases worked out by hand in `tests/test_scan.py`. `tests/test_app.py` walks the path above.
- **Not included:** sign-in, a shared toolkit, connections to document stores, and reading files.
