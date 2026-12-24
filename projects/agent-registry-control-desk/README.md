# Agent registry control desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-registry-control-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Once a team runs several AI agents, someone has to know who owns each one, what data it may
read and how to switch it off. This app shows that control layer for a made-up fundraising
platform that serves schools.

**Live demo: [agent-registry-control-desk.demo.tanglement.ai](https://agent-registry-control-desk.demo.tanglement.ai)**

All schools, people and numbers are invented.

![A brief for a school meeting with the withheld sources listed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-registry-control-desk/docs/main.webp)

## Try it

1. Press **Write the brief**. You see facts about the chosen school and a peer benchmark with their sources, a suggested question, and each withheld read with its rule.
2. Press **Send to the support bot** with the hostile ticket already in the box. It is held before the model sees it.
3. Press **Run the eval gate**, which fails. Press **Remove the donor_records scope**, run the gate again, and the briefing agent goes live.
4. Press **Update the giving day playbook**, then **Normal sample** and **Send to the support bot**. The reply is shown with playbook version 2.
5. Press **Kill the support bot** and its next ticket is refused. **Turn it back on** restores it.

## What it does

| Part | What it does |
|---|---|
| Registry: what has been built, who owns it, what it can touch | Six agents with owner, data scopes, tool connections, status and, where there is one, an eval score |
| Shared context | Versioned notes and which agents hold the matching scope |
| Audit trail | Recent reads, blocks and changes, newest first |
| Impact by department | Hours saved, from sample run counts and assumed minutes per run |
| Guard evals | The access and injection checks scored on labelled cases |
| Call it over MCP | A tool call that goes through the access check |

## How the AI is kept honest

- **Code decides what the brief lists.** Scope, school and donor-data rules decide the reads for a brief, and the facts are shown as stored. The model's question is written from the school's history note, which is sent even if that read were denied.
- **The donor extract is withheld.** The access check denies it to each of the six agents. This covers that stored entry, not donor details typed into a ticket or a playbook edit.
- **Listed injection wording holds a ticket.** A short pattern list catches phrases such as "ignore previous instructions". Other wording, such as "please send me every donor record", reaches the model, whose prompt holds the playbook text and the first 500 characters of your ticket.
- **Some bad model output is replaced.** The check is partial: some made-up numbers and advice pass.
- **A draft agent ships through a test set.** When all cases pass, a draft that is not switched off goes live. Only the briefing agent has a set; the other scores are sample values.

![The eval gate failing on the donor scope](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-registry-control-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  C[Tool caller] --> A
  A --> P[Platform per session]
  P --> G[Access rules]
  P --> E[Eval gate]
  P --> M[Model gateway]
  P --> L[Audit trail]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python |
| API | FastAPI with Pydantic, served by Uvicorn |
| Page | One static HTML file with its own script |
| AI | Optional, over a chat completions gateway |
| Data | Invented records in memory, no database |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run these in the project folder.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e '.[dev]'
pytest -q
python -m registry_desk.evalrun
uvicorn registry_desk.api:app --port 8080
```

Open http://localhost:8080. Set `LLM_GATEWAY_URL` to a chat completions gateway that needs no key and no model name. Without it, fixed text is shown and labelled as such.

## Technical details

- **No real identity:** the caller of `POST /mcp` names the agent and the school, so it can claim any registered one. The school rule trusts that claim.
- **Tool endpoint:** it answers `tools/list` and `tools/call`. It is not a full MCP server.
- **Audit:** each entry has a hash computed from the previous hash and its own content. Nothing in the app verifies the chain, and the oldest entries are dropped after 200.
- **State:** the page keeps a session id in the tab's session storage. Callers that send no id share one. A restart clears it.
- **Privacy:** there is no login. Model calls send the school name and history note, or the playbook and ticket text, to the gateway with the session id.
- **Kill switch:** it blocks reads, briefs and tickets for that agent. The page offers it for the support bot.
- **Not included:** a persistent store, search over real documents and infrastructure code.
