# AI idea intake board

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-idea-intake-board.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
![Claude Sonnet 5.6](https://img.shields.io/badge/Claude-Sonnet_5.6-D97757)

Many departments want AI tools, and someone has to say which may be built, how, and what must happen
first. This board answers for each idea, puts the ideas in a queue and shows which parts they can share.

**Live demo: [ai-idea-intake-board.demo.tanglement.ai](https://ai-idea-intake-board.demo.tanglement.ai)**

The departments, ideas and vendors are made up. There is no patient data. This is a working example of
rules, not legal advice.

![The intake board with one idea stopped](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-idea-intake-board/docs/screenshot.png)

## Try it

1. Press **Open the stopped idea**. The idea "Find why a prescription refill was rejected" is stopped: patient data would go to a vendor without a business associate agreement, the contract a vendor signs before it may receive such data.
2. Press **Pick it for me**, which sets **Where the data goes** to a vendor with that agreement. **What changed** shows "Not now → Agent", four added approvals and a move from place 10 to 8.
3. Press **Set it for me**, which sets **Data used** to de-identified. A de-identification check appears, two approvals drop, and the idea is marked for a person because the words still mention names.
4. Press **Next**, then **Close the tour**.
5. Press **Reset sample data**. The idea is stopped again.

## What it does

| Part | What it does |
|---|---|
| Intake board | One line per idea in queue order: how to build it, data class, who must approve and warnings |
| The facts | Seven lists per idea. Change one and the server works everything out again |
| Decision record | The rule that decided, why simpler was not enough, and owned review and readiness steps |
| What the words say | Facts read from the requester's own words, set against the form |
| Build once, use again | Shared parts, such as a document search over one source. The first idea in the queue builds it, later ones reuse it |
| New idea | Adds your own idea from the same lists, with optional words of up to 600 characters |

## Who runs it this way

- [AI agent orchestration patterns](https://learn.microsoft.com/en-us/azure/architecture/ai-ml/guide/ai-agent-design-patterns): use the lowest level of complexity that reliably meets the need.
- [Building effective agents](https://www.anthropic.com/engineering/building-effective-agents): use agents where the number of steps cannot be predicted and no fixed path can be written.
- [45 CFR 164.502(e)](https://www.law.cornell.edu/cfr/text/45/164.502): protected health information may go to a business associate with satisfactory assurance, set down in a written agreement.
- [45 CFR 164.514(b)](https://www.law.cornell.edu/cfr/text/45/164.514): two ways to de-identify health information.

The queue order, the review names and the owners are this example's own choices.

## How the AI is kept honest

- **The model decides nothing.** One table in `rules.py` picks the pattern, data class, reviews and readiness list from the form. The same form always gives the same answer.
- **Every quoted sentence is checked.** A fact counts only if its sentence is really in the text. The limit: this does not check that the sentence means what the model says.
- **Disagreement goes to a person.** Code compares the facts with the form and marks a clash. The mark changes no decision.
- **Recorded answers are labeled.** A Claude model read the sample ideas once. Prompts and answers are in the repository.
- **A new idea still gets read without a model.** With `LLM_GATEWAY_URL` set, a model reads your words. Without it, or if the call fails, simple word rules do, and the page says which.

![A changed idea with its decision record](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-idea-intake-board/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|forms| A[FastAPI]
  A --> Q[board.py: queue and shared parts]
  Q --> R[rules.py: rules table]
  Q --> T[reading.py: check and compare]
  T --> F[(recorded readings)]
  T -. new words, optional .-> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Page | Plain HTML, CSS and JavaScript, no build step |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| AI | Recorded Claude Sonnet 5.6 readings; optional gateway |
| Tests | pytest and ruff |
| Container | Docker, `python:3.11-slim` |

## Run it

Needs Python 3.11 or newer. Then open http://localhost:8080.

```bash
cd projects/ai-idea-intake-board
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m ideaboard
```

## Technical details

- **Privacy:** no sign-in, cookies or database. Your changes stay in the page and are gone on reload. With a gateway set, the words of a new idea are sent to it.
- **Limits:** 60 characters for a name, 600 for the words, 20 new ideas.
- **Data:** eleven made-up ideas in `ideas.json`. `record.py` records new readings with the `claude` command line tool.
- **Tests:** every rules row, the stop and its ways out, reuse, reading checks, fallback.
- **Assumption:** requesters answer the form truthfully. The words are a second look, not proof.
- **Left out:** sign-in, saved history, and cost estimates, which would need real figures.
- **Main choice:** rules decide, a model only reads. A model choosing the pattern could answer one idea two ways.
- **At ten times the size:** ideas move to a database, rules get versions and dates, and the board gets filters by department.
- **Real data:** request texts could name patients. A real version needs a chosen storage region, access control, a retention period and an agreement with any model vendor.
