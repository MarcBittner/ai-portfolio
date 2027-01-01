# Check a reporter's AI helper before other newsrooms use it

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://newsroom-agent-answer-check.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
![Claude, recorded answers](https://img.shields.io/badge/Claude-recorded_answers-D97757)

A reporter built an AI helper that answers questions about the town. An editor has to say whether other
newsrooms may use it. This app checks each sentence against the article it cites and says what a question would cost.

**Live demo: [newsroom-agent-answer-check.demo.tanglement.ai](https://newsroom-agent-answer-check.demo.tanglement.ai)**

All data is made up.

![The decision, the cost and the worst answer beside its source](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/newsroom-agent-answer-check/docs/screenshot.png)

## Try it

1. Press **Check this agent**. You read "Not yet: 5 of 60 answers say something the cited source does not", the price of an answer, and one answer with ", which is today" struck out.
2. Under **Change the agent**, tick all three boxes and press **Check again**. Now no sentence is unbacked and two wait for an editor.
3. Untick **Search only this newsroom's folder, not everything** and press **Check again**. One answer now says there is no source although the archive has it. Each combination was recorded once, so a difference this small can be chance.
4. Press **Download the 60 questions as CSV**, then **Reset sample data**.

## What it does

| Part | What it does |
|---|---|
| Decision | Counts unbacked answers, wrong refusals and sentences for the editor |
| Cost | No Copilot credits for licensed staff, the only ones who can use an agent that reads SharePoint. In Copilot Studio without a licence: 2 credits a generated answer and 10 more with tenant graph grounding, at an assumed 300 questions a month in each of 220 newsrooms |
| Worst answer | Each sentence beside its article, the passage marked, the question for a named editor |
| Change the agent | Three prepared fixes, each shown as a change in the agent's manifest |
| Trust | The checker compared with marks |
| Agent | A Microsoft 365 Copilot declarative agent manifest, version 1.9 |
| Downloads | The test set as CSV, with the headings Question and Expected response |

## How the AI is kept honest

- **A link proves nothing.** The quoted passage must be in the cited article, letter for letter.
- **Figures and names must agree.** Dates, names and a leading "yes" are compared with the source. Extra rules catch a corrected figure, a postponed vote, a county figure given for the town, "police said" stated as fact, and the name of a minor.
- **Doubt goes to a person.** Guesses and plans told as done go to the editor. No model decides them.
- **The checker is counted.** 133 sentences of the two main versions were marked before the checker was written. It agrees on 122. It passed none of the 2 marked unbacked, stopped 1 marked good and sent 8 good ones to the editor. The limit: the model that built the demo made the marks and fixed the checker after seeing them, so this is no test on unseen text.
- **Sense is not read.** A sentence that keeps the words and changes the meaning can pass.

The answers are recorded from a Claude model given the agent's instructions and files, and asked for a
source and a passage per sentence. Microsoft Copilot did not run, and it picks passages its own way. The
prompts are in `record/prompts/`. With `LLM_GATEWAY_URL` set, a model may word the editor's question; code
rejects new names or figures. Otherwise a fixed rule words it, and the page says which.

![The flagged sentences and the agreement count](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/newsroom-agent-answer-check/docs/detail.png)

## Who runs it this way

- [Test sets for agent evaluation](https://learn.microsoft.com/en-us/microsoft-copilot-studio/analytics-agent-evaluation-create): CSV import with the headings Question and Expected response, up to 100 questions of 1,000 characters.
- [Copilot credit rates](https://learn.microsoft.com/en-us/microsoft-copilot-studio/requirements-messages-management): 2 for a generative answer, 10 for tenant graph grounding, no charge for licensed staff.
- [Knowledge sources of a declarative agent](https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/knowledge-sources): SharePoint files need a Microsoft 365 Copilot licence.
- [Declarative agent manifest 1.9](https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/declarative-agent-manifest-1.9), tested against [Microsoft's JSON schema](https://developer.microsoft.com/json-schemas/copilot/declarative-agent/v1.9/schema.json).
- [AP news values](https://www.ap.org/about/news-values-and-principles/introduction/): correct mistakes fully and quickly.

## Architecture

```mermaid
flowchart LR
  R[record/record.py] --> F[(recorded answers, JSON)]
  B[One page] --> A[app.py: FastAPI]
  A --> G[agent.py: manifest and fixes]
  A --> C[checker.py]
  F --> C
  D[(invented archive, JSON)] --> C
  A --> E[editor.py: the question]
  E -. optional .-> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Page | One HTML file with plain JavaScript |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Data | JSON files in the image, no database |
| Tests | pytest, ruff |
| Container | Docker, python:3.11-slim |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/newsroom-agent-answer-check
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m answercheck
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** visitors send only ticked boxes. Nothing is kept or logged.
- **Limits:** 60 questions, 28 short documents, English only.
- **Data:** `record/` holds the scripts that write the archive and marks.
- **Tests:** the traps, wrong refusals, the manifest schema, CSV limits, fixes and fallback.
- **Assumptions:** 220 newsrooms and 300 questions each a month.
- **Left out:** chat, sign-in, live answers, a confidence score: the job is yes or no.
- **Main choice:** fixed rules, not a model as judge, which reads meaning better but fails in ways hard to list.
- **Ten times the size:** search picks passages first; answers run in batches.
- **People's data:** none is real. Real court and police names need the paper's rules and legal advice.
