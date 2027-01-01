# Rule or agent: which one does this step need?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://rule-or-agent-step-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
![Claude Sonnet, recorded](https://img.shields.io/badge/Claude_Sonnet-recorded-D97757)

Someone has to say which steps of a job need an AI agent, which need only a rule, and which should
change. This app answers from what people actually decided before, not from opinions or scores.

**Live demo: [rule-or-agent-step-check-demo.tanglement.dev](https://rule-or-agent-step-check-demo.tanglement.dev)**

The seller of surplus goods, its people, items, past cases and all figures are made up.

![Seven steps drawn as lanes, each with its answer](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rule-or-agent-step-check/docs/screenshot.png)

## Try it

1. Press **Check every step**. The first line reads "7 steps. 3 need only a rule, 1 is worth an AI agent, 2 should be redesigned, 1 is best left alone."
2. Press the **Sales channel** box. A three-line rule repeats 196 of 200 newer decisions. Always answering "online auction" would repeat 151.
3. Press **Inspection visit**. The limit changed on 14 September 2026, so the old rule fails. **Download for the developer** gives the new rule and 200 test cases.
4. Under "How many wrong decisions in 100 may this step make?" choose **1**. Sales channel becomes "A rule, in part": the rule takes 91 of 100 items, a person gets 9.
5. Choose **8**. Minimum price becomes a rule, and the line on top says so. **Reset sample data** brings back the first visit.

## What it does

| Part | What it does |
|---|---|
| Description | Nine plain sentences, read into seven steps |
| Lanes | One lane a person, one box a step, gaps as long as the waiting |
| A rule | A short rule from the older 400 items repeats the newer 200 within the mistakes allowed |
| An AI agent | No short rule fits, two people agree, and the answer is in a written note |
| Redesign | People decide differently or slip too often, or a long wait ends in an almost certain yes |
| Leave it | Too little time to pay back building, with the sum shown |
| Totals | Hours of work saved a month, and days of waiting removed, never added together |
| Download | A workflow definition, acceptance cases as CSV, and build notes |

## How the AI is kept honest

- **The model only reads the description.** A Claude model turned the sentences into steps once. The reading is saved with its prompt, and no model runs in the app.
- **Code checks the reading.** Each step must quote a real sentence, name the person the log shows, and match one log activity in order.
- **The rule never sees what it is tested on.** It has at most six lines, learns from older items, and is shown next to the score of always giving the common answer.
- **A changed policy is not agent work.** If a rule from recent items repeats what the old rule cannot, the page names the date.
- **Agreement is measured.** It needs 30 items decided twice. With fewer, and no rule that passes, the answer is "Cannot tell yet".

![The inspection step with its changed limit](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rule-or-agent-step-check/docs/detail.png)

### How often it is right

40 made steps with a known nature, limits set on 40 others, 3 wrong in 100 allowed:

| | Sorted right | Agent where a rule does it | Rule where text must be read | Cannot tell |
|---|---|---|---|---|
| Usual checklist | 20 | 4 | 6 | 0 |
| This check | 33 | 1 | 0 | 2 |

The checklist says "agent" for free text plus judgment words. It cannot answer "redesign". On the 20 true rule or agent steps it got 10, this check 14. One miss: a step made as a rule, with a rare answer and 4 in 100 slips, was called agent work.

This is a small test on steps we made. It is not fully blind: the first count (26 of 40) was read before three fixes were added.

## Who runs it this way

Microsoft's public guidance draws the same line between predictable steps and agents:
[AI-powered automation](https://learn.microsoft.com/en-us/microsoft-copilot-studio/guidance/ai-powered-automation)
and [agent business strategy](https://learn.microsoft.com/en-us/azure/cloud-adoption-framework/ai-agents/business-strategy-plan).
These pages could not be opened from the build machine; web search summaries showed this advice.

The log uses case, activity and time columns, as process mining tools expect. The download uses the
[Logic Apps workflow definition language](https://learn.microsoft.com/en-us/azure/logic-apps/logic-apps-workflow-definition-language).
Testing a rule on past decisions before building is this demo's own method, not Microsoft's.

## Architecture

```mermaid
flowchart LR
  G[data.py: made-up log] --> D[(SQLite file)]
  D -->|SQL: volumes, minutes, waits| J[judge.py and rules.py]
  T[story.txt and recorded reading] --> C[reading.py: check]
  J --> A[FastAPI]
  C --> A
  A --> P[Static page]
  J --> W[workflow.py: download]
  W --> A
```

## Stack

| Layer | Choice |
|---|---|
| Page | One static page, plain JavaScript |
| API | Python 3.11, FastAPI, Uvicorn |
| Rules | Own small decision tree |
| Data | SQLite, plain SQL |
| AI | Recorded answers of a Claude model |
| Tests | pytest, ruff |
| Container | Docker, python:3.11-slim |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/rule-or-agent-step-check
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests
pytest -q
python -m stepcheck
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** no sign-in, no typed input, nothing a visitor sends is stored.
- **Limits:** Power Platform does not run here, so the download is not an importable package.
- **Not verified:** the definition was not checked against the published schema, which the build machine could not download.
- **Data:** 600 items from a fixed seed, 60 double checks per step (12 for the export step).
- **Tests:** each answer, the changed limit, the lopsided step, no peeking at newer items, and the download repeating the page's score.
- **Assumptions:** 16 hours to build a rule, 60 for an agent, 12 months to pay back, 3 minutes to check an agent's answer.
- **Left out:** uploading your own log and building an agent, to keep one job.
- **Main choice:** an own 6-line rule finder, not scikit-learn, to keep the image small.
- **At ten times the size:** compute results once per log and store them, and index the database.
- **Real data:** a real log names staff. Have legal confirm the duties where it is held before loading one.
