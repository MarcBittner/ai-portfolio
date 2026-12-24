# Which People tasks can an AI agent take?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://lifecycle-handoff-mapper-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)
[![Model: Qwen2.5 3B](https://img.shields.io/badge/model-Qwen2.5--3B-6f42c1)](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct)

A People team wants help from AI with onboarding, background checks and leave. First it has to know how
the work really moves. This app maps each step, says whether an agent may do it, draft it or must leave
it to a person, shows where work gets lost between systems, and runs sample cases under those rules.

**Live demo: [lifecycle-handoff-mapper-demo.tanglement.dev](https://lifecycle-handoff-mapper-demo.tanglement.dev)**

All people, numbers and workflows are invented. No message is sent and no vendor is called.

![The onboarding map with its gaps and the verdict on each step](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lifecycle-handoff-mapper/docs/main.webp)

## Try it

1. On **1. Workflow map**, press **Background check**. A table lists where work gets lost, and each step below carries its verdict and the reason.
2. Press **2. Run a case**, pick "Ana R., result needs review" and press **Start the case**. The first step is done, then the case waits for People Ops to send the order.
3. Press **Agent asks for salary**. The log shows a refusal and the fields that step may read.
4. Press **Approve the draft**, then the **Done by** button twice. The review and the offer decision go to people, and the case closes.
5. Press **4. Map your own process**, keep the sample or type your own steps, and press **Map these steps**. Each line comes back with a verdict and the name of what read it. The model can take up to a minute.

## Screens

| Screen | What it does |
|---|---|
| Workflow map | Gaps and handoffs, then who does each step, in which system, with which fields |
| Run a case | Moves a sample case step by step, holds for approval and logs each event |
| What to build first | Ranks the three workflows by hours returned, feasibility, data readiness and sensitive data |
| Map your own process | Turns a plain description into steps with verdicts |

## How the AI is kept honest

- **The verdict comes from rules.** The model reads your lines, and `rules.py` decides who does them. The limit: the rules are only as good as the flags they are given.
- **The model can add caution, not remove it.** A keyword reader checks each line too, and the stricter reading wins. The limit: a line that both readers misread gets the wrong verdict.
- **A partial reply is thrown away.** If the model skips or invents a line, the keyword reader answers alone and the screen says so. The limit: it cannot spot a right count with wrong judgment.
- **A step reads its own fields.** A request for another field is refused and logged. The limit: this is a check inside the app, not the access control of a real HR system.
- **Missing data stops the case.** The agent hands it to the owner and does not fill the gap. The limit: it checks that a value is there, not that it is true.

![A finished background check with the refused salary request in the log](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lifecycle-handoff-mapper/docs/run.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI]
  A --> W[Invented workflows and cases]
  W --> R[Verdict and gap rules]
  A --> Q[SQLite ranking query]
  A --> C[Case runner with field scopes]
  C --> R
  A -->|your own steps| M[Model through an LLM gateway]
  M --> K[Merge with keyword reader]
  K --> R
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, one HTML page |
| Data | Python records, SQLite for the ranking |
| AI | Qwen2.5 3B behind an OpenAI-style gateway, replies checked with Pydantic |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest
uvicorn handoff.api:app --port 8080
# optional: export LLM_GATEWAY_URL=<an OpenAI-compatible base address>
```

## Technical details

- **Verdict order:** a decision about hiring, pay or performance goes to a person, then a step needing judgment. A step that cannot be undone, takes input from outside a system interface or writes a sensitive field becomes a draft. The rest go to the agent.
- **Ranking:** hours returned counts agent steps in full and drafted steps at 0.7. The score multiplies that by the feasible share, the share of data from a system, and one minus half the sensitive share. The weights are assumptions; the query is on screen.
- **Privacy:** typed steps are sent to the model and are not stored. Do not paste real employee data.
- **Limits:** runs live in memory, the newest 200 are kept, and a restart clears them. The description reader takes at most 12 steps. There is no sign-in and no link to a real HR system.
