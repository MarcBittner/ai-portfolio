# A sign-in automation that repairs itself when the page changes

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://self-healing-login-workflow.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Playwright](https://img.shields.io/badge/Playwright-2EAD33?logo=playwright&logoColor=white)](https://playwright.dev/)

Scripts that sign in to a supplier's website break when the supplier redesigns a page. This app finds the
broken step, repairs it, tests the repair in a real browser and decides whether a person must approve.

**Live demo: [self-healing-login-workflow.demo.tanglement.ai](https://self-healing-login-workflow.demo.tanglement.ai)**

The supplier, its pages and the credentials are invented and live inside the app.

![A repaired run with its decision and the text the model was shown](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/self-healing-login-workflow/docs/main.webp)

## Try it

1. With `button-renamed` chosen, press **Run the workflow**. The result reads `auto-healed`: the sign-in step failed, was repaired and passed a second run.
2. Open **Exactly what the model is shown**. You see the broken step and a numbered list of the page's elements.
3. Choose `rotate-moved` and run. It stops before changing the password. Press **Approve the repair and run it** to finish.
4. Choose `injected` and run. The page tries to get the password typed into a form on another site. The result reads `quarantined`.
5. Press **Run the benchmark**. Six page versions are replayed and compared with the expected outcome.

## What it does

| Part of the page | What it does |
|---|---|
| Change the vendor's page | Six versions of the supplier's site, from unchanged to hostile |
| Run the workflow | Signs in, enters a one-time code and changes a service account password |
| Repair | Shows old and new target, and the prompt |
| Replay | Lists the steps each attempt reached, with a screenshot that hides input boxes |
| Secret check | Searches prompts, logs and run state for the values used |
| Run the benchmark | Shows ship or blocked for the whole set |

## How the AI is kept honest

- **The prompt is built from placeholders, not credentials.** The stored steps hold names, and the runner fills in values as it types. The page summary does not read what is in input boxes. A supplier page that printed a password in a button label would still reach the model.
- **A repair pick is checked before use.** It needs an id. A password repair takes only a password box. An element is refused if its form action or link is plainly another site's address. Disguised addresses, and a button that overrides its form's address, can get through. Other fill repairs take a non-password input that matches the step's words, so a wrong one could pass. Recorded steps that still work are not checked.
- **A repair must pass a fresh run.** The whole workflow runs again in a clean browser session before the result reads `auto-healed`. One run makes at most three repairs.
- **A repaired Rotate click is held for approval.** A first run from the page stops before it. A repaired password field is not held. Approval is a flag with no sign-in, which an API call can send at once. The approved run picks the repair again instead of reusing the one you saw.
- **Some hostile pages are quarantined.** Each page that gets a repair attempt is searched for buttons, inputs, selects or links with a plain off-site address, even an ordinary link. A stopped request to another host also quarantines the run.

![A quarantined run on the hostile page](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/self-healing-login-workflow/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Page] --> A[FastAPI app] --> R[Runner] --> B[Headless Chromium] --> V[Simulated supplier site]
  R -->|step failed| X[Repair and checks]
  X -.->|element list| G[Model gateway]
  X --> R
  R --> D[Decision and secret check] --> P
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Browser | Playwright with headless Chromium |
| Page | One static HTML file with inline script |
| Models | A gateway set by `LLM_GATEWAY_URL`; a rule-based picker without it |
| Tests | pytest, and a six-case benchmark |

## Run it

Needs Python 3.11 or newer and network access to install packages and the browser.

```bash
cd projects/self-healing-login-workflow
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
python -m playwright install --with-deps --only-shell chromium
pytest -q
python -m healer.bench   # exit 1 if a case misses
uvicorn healer.api:app --port 8080
```

## Technical details

- **Privacy:** credentials are made up for each run. When a model is asked, the gateway receives a fixed instruction, the broken step with its old selector and placeholder name, the page's elements with their labels, and your forwarded address.
- **Data:** the supplier's site is served by intercepting the browser's requests.
- **Choosing without a model:** if there is no gateway, or the model's pick fails the checks, a word-matching rule tries to pick. It can find nothing.
- **Benchmark:** it uses the rules only, so it says nothing about a model.
- **Tests:** they cover some of the element checks, the decisions and the secret search. Browser tests are skipped when Chromium is missing.
- **Limits:** one recorded workflow, no CAPTCHA, runs take turns, and results are not saved.
