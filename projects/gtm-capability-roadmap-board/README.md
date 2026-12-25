# A shared roadmap board for go-to-market requests

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://gtm-capability-roadmap-board.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Sales, finance, marketing and customer teams all want changes to the same customer, quoting
and contract systems, more than fits at the starting capacity. This board ranks the requests,
shows what a choice pushes out, and holds back a release until it has passed user testing.

**Live demo: [gtm-capability-roadmap-board.demo.tanglement.ai](https://gtm-capability-roadmap-board.demo.tanglement.ai)**

All teams, requests and figures are invented.

![The ranked list of requests with the stages from lead to cash](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gtm-capability-roadmap-board/docs/main.webp)

## Try it

1. Press **Reset sample data**. Twelve requests appear, ranked and placed in a quarter or deferred.
2. Click Custom quote layout builder in the list, type a reason in **Reason for the override**, choose **Q1** and press **Pin to quarter**. Under **What that decision moved** you see which requests changed quarter.
3. Press **Show list for IT** to see the single ranked list with your reason in it.
4. Click Block quotes above the discount limit without approval, press **Draft requirements with AI**, read the three criteria and press **Approve criteria for build**.
5. Set the three results to Pass, choose Finance as **UAT tester's team** and press **Save UAT results**. The reasons listed include that the tester is from the team that asked for the change. Choose Sales, tick **Training and release note done**, save, then press **Release**.

## What it does

| Part | What it does |
|---|---|
| Delivery capacity | Sets the points per quarter, from 13 to 80, then **Re-plan** places the work again |
| Ranked requests | The list with score, effort and quarter; click a row to work on it |
| Lead-to-Cash | Open and deferred requests at each step, with a tag for financial controls |
| Unified list | The plan as text for the technology team, built when you press **Show list for IT** |

## How the AI is kept honest

- **The model writes criteria, not the ranking.** The score and the quarters come from a formula and a placement rule in `rules.py`. The limit: the value, confidence and fit that go into the score are typed-in invented figures.
- **A draft needs three lines of the right shape.** Each must start with Given, after any bullet or number, and hold "when" and "then"; a text reply with fewer such lines gives the standard template. The limit: a line can have the shape and still say something wrong or repeat another.
- **A draft shows where it came from.** It carries the label the model service sends, or "language model" if it sends none, or says it is the standard template, and you can edit the text before approving. The limit: your edits do not change the label.
- **Release checks what was saved.** It is refused if criteria are not approved, a saved result is failed or not tested, no tester was saved or training was not saved as done. The limit: changes on screen that you have not saved are not checked, and there is no sign-in.
- **SOX work wants a second team.** For requests tagged SOX (financial controls), release is refused when the saved tester team is the requesting team. The limit: it compares the team name exactly, and nothing checks who presses the buttons.

![The page after the steps above](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gtm-capability-roadmap-board/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Scoring and release rules]
  A --> S[(State in memory)]
  A --> D[Criteria drafter]
  D --> M[Optional language model]
  D --> T[Standard template]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, Pydantic |
| Page | One HTML file with its own script |
| AI | A chat completions endpoint, optional |
| State | Python state, not saved |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run these from this folder, then open http://localhost:8080.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m gtmboard
```

## Technical details

- **Score:** yearly value in thousands of dollars times confidence, plus 40 for each point of strategic fit, divided by effort points.
- **Placement:** pinned work goes where you put it. The rest, SOX work first and then by highest score, goes into the first of three quarters with room, or is deferred. A pin needs a written reason and can fill a quarter past its capacity.
- **Model:** set `LLM_GATEWAY_URL` to the base address of a chat completions service; the app sends no key and no model name. Without it, or if the service refuses the connection or returns an HTTP error, the template is used and the page says the model was unavailable.
- **Privacy:** state is shared by all visitors and reset on restart. A draft sends the invented request text to the model service.
- **Tests:** pytest covers the capacity limit, SOX ordering, override reasons, the shape check on model drafts, and release refusals for a failed result, the SOX tester and missing training.
- **Not included:** a database, links to real customer, quoting or contract systems, and dependencies between requests.
