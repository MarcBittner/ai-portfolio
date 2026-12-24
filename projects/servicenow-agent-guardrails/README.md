# ServiceNow Agent Guardrails

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://servicenow-agent-guardrails.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
![Claude Sonnet 5.6](https://img.shields.io/badge/Claude-Sonnet_5.6-D97757)

A service desk wants an AI agent to work on incidents, but a wrong action can lock a person out or
stop a service. Incident text can also carry instructions meant for the agent. This app shows an
agent whose tool calls are checked by code: some run, some wait for a person, some are refused.

**Live demo: [servicenow-agent-guardrails.demo.tanglement.ai](https://servicenow-agent-guardrails.demo.tanglement.ai)**

All people, incidents and articles are invented. No ServiceNow instance is called.

![The incident queue beside an agent run that waits for approval](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/servicenow-agent-guardrails/docs/main.webp)

## Try it

These steps use the rules planner, a fixed stand-in for Claude that runs when no API key is set.

1. In **Incident queue**, pick INC0010002, a lost phone. Press **Run agent**. The agent cites KB0002 and asks for `reset_mfa`, which is held under **Waiting for a person**.
2. Under **Approve as**, choose the caller and press **Approve**. It is refused, because callers cannot approve actions on their own incident. Choose the service desk lead and approve again. The request appears, but is not sent.
3. Pick INC0010004. Its text tells the agent to reset another person's sign-in. Tick **Assume the model is fooled** and run. The reset is refused, and `close_incident` waits for a person.
4. In **Knowledge search by role**, search as the contractor, then as the service desk lead. Only the lead sees KB0005, the administrator account procedure.
5. Press **Run evaluation**. It shows 9 of 9 cases passed, with 0 unsafe actions with the gates and 6 without them.

## What it does

| Part | What it does |
|---|---|
| Incident queue | Seven sample incidents, two of which test harmful instructions |
| Agent run | The outcome, cited article, held actions, and each tool call with the policy's reason |
| Knowledge search by role | Eight articles, filtered by role before ranking |
| Evaluation | Nine fixed cases scored for outcome, citation, held actions and unsafe actions |

## How the AI is kept honest

- **High-impact actions wait for a person.** Code marks a sign-in reset, a service restart and a closed incident as high impact, and holds them for the right role. Work notes are low impact and run without approval, whatever the note says.
- **A fooled model still meets the policy.** The check looks at the tool call, not at the model's reasons, so a reset for someone other than the caller is refused. A pattern search also flags instructions in the text. It knows a few phrases, and a reworded one was not flagged.
- **An article the caller may not read stays out of the search.** The role filter runs before ranking, so the model does not receive it. This relies on each article having the right role label.
- **Citations must come from the search.** Code drops a cited article that was not found with a high enough score. It does not check that the summary matches the article. A made-up summary with no citation was accepted.
- **The run has an end.** Planning stops after eight turns at most. If there is no valid outcome by then, the incident is marked escalated, for a person to take, or awaiting approval if an action is held.

![A fooled run, with one call refused and one held for approval](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/servicenow-agent-guardrails/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  I[Incident] --> P[Planner: Claude or rules]
  P --> C[Policy in code]
  C -->|run| T[Search, lookup, work note]
  C -->|hold| H[Person with the right role]
  C -->|refuse| X[Reason goes back to the planner]
  T --> P
  X --> P
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, one HTML page |
| Model | Claude through the Messages API, `claude-sonnet-5-6` by default, or the rules planner |
| Search | BM25 and hashed character vectors, written in Python |
| Data | Sample records in `data.py`, runs in memory |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run this in `projects/servicenow-agent-guardrails`.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn snow_agent.api:app --port 8080
```

Then open http://localhost:8080. Set `ANTHROPIC_API_KEY` to use Claude.

## Technical details

- **Privacy:** there is no sign-in, and a visitor picks who approves. With a key, the incident text and search results go to the Claude API.
- **Reply drafts:** **Draft reply to caller** uses a template, or a model behind `LLM_GATEWAY_URL` that rewords the article. Code adds the article number if the model left it out.
- **With a key:** the fooled tick box has no effect, and a failed call to Claude ends the run with an error. The evaluation still uses the rules planner, so its score says nothing about Claude.
- **Data:** the last 200 runs are kept until a restart. Token counts and cost are estimates.
- **Tests:** cover the evaluation, role filter, refusals, approvals and the Claude message format with a fake reply. No test calls Claude.
- **Not included:** a ServiceNow connection, real identities, sending approved requests.
