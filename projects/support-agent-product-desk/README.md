# Support Agent Product Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://support-agent-product-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A customer support agent can give wrong answers, and fixing one may break another that works.
This app lets a support lead read what the agent said, try a change on test conversations before
publishing it, rank the follow-up work and report the week.

**Live demo: [support-agent-product-desk.demo.tanglement.ai](https://support-agent-product-desk.demo.tanglement.ai)**

All customers, conversations and numbers are invented. The agent is scripted, and no language model is called.

![The test table after a safe change](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/support-agent-product-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**, keep the first conversation selected, leave the boxes empty and press **Save score**. The agent did nothing right there, so you see full agreement with the team lead and where the fix belongs.
2. Press **Test a fix**. Tick **Duplicate or disputed charge** and **Any message that mentions money or credits**. The result is blocked, because the broad rule breaks conversations that work today.
3. Untick the money rule and tick **Failed generation**. The result reads safe to publish. Press **Publish to the agent**.
4. Open **3. Roadmap**. Set the project about returning credits to **Shipped**, then press **Brief for Product** on any project that has the button.
5. Open **4. Weekly report** for the week's figures, their drivers and what shipped.

## Screens

| Screen | What it does |
|---|---|
| Review conversations | Score a conversation against the rubric and compare with the lead |
| Change and test | Tick rule changes and see each test conversation pass or fail |
| Roadmap | Rank projects by weighted volume, impact and revenue, and move their stage |
| Weekly report | Containment, escalation, satisfaction and ticket drivers, with the SQL |

## Why it is built this way

- **The server holds the publish gate.** A rule set that breaks a passing test conversation, or fixes none, is refused. It only knows the test conversations, so a case that still fails does not block.
- **Shipped waits for the change.** A project tied to a rule cannot be moved to Shipped until the rule is published. The limit: projects without a rule are not held to this.
- **The agent is a script.** Replies come from fixed rules in code, so the effect of a change is visible. It shows nothing about how a real model would answer.
- **The ranking weights are on screen.** Three sliders set the weight of volume, impact and revenue. Impact and revenue are estimates typed into the sample data.

![The roadmap with its weights](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/support-agent-product-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> E[Scripted agent and test run]
  A --> R[Roadmap ranking]
  A --> S[(SQLite in memory)]
  S --> W[Weekly report]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or newer |
| Web | FastAPI, Uvicorn, plain JavaScript |
| Validation | Pydantic |
| Database | SQLite in memory, for the ticket numbers |

## Run it

You need Python 3.11 or newer.

```bash
cd projects/support-agent-product-desk
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
PYTHONPATH=src uvicorn agentdesk.api:app --port 8080
```

Then open http://127.0.0.1:8080.

## Technical details

**Test set.** It starts with conversations written into `data.py`. **Add to test set** appears for a reviewed conversation that is not in it yet and needs a fix. The server accepts it only where an expected behaviour is written, which is the stuck render topic.

**Weekly numbers.** They come from SQL over a ticket table in memory, and the report can show the queries. Publishing a rule does not change these numbers.

**Shared state.** There is one workspace for all visitors, so someone else's click can change what you see. **Reset sample data** restores it, and so does a restart.

**Privacy.** The app has no sign-in, and the page has no free-text box. Do not treat it as a place for real tickets.

**Tests.** `tests/test_desk.py` covers the publish gate, the shipping rule, ranking, the weekly figures, adding a test case, the brief and bad input.

**Not included.** No real support tool, no model, no accounts and no stored history.
