# Should every AI coding agent get this change?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-skill-ship-check.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Someone changes the instructions every AI coding agent follows. This page says whether the change should
go out, and whose permission each action of one night used.

**Live demo: [agent-skill-ship-check.demo.tanglement.ai](https://agent-skill-ship-check.demo.tanglement.ai)**

The people, agents, tasks, repository and prices are made up.

![The answer on a skill edit beside one action traced to a person](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-skill-ship-check/docs/screenshot.png)

## Try it

1. Read the first answer, for **If a test still fails, switch it off**: **Do not ship**. It finishes 60 tasks instead of 46, but 14 of them only by switching off a failing test, and those break later.
2. Under **Change to test** choose **Run the tests, never copy a number** and press **Test this change**. The answer is **Ship it**: 56 finished and all 56 still right.
3. Under **Take away the right to** choose **change files**, **from the** **billing developer**, and press **Run the night again**. 200 more actions are stopped, across the fixer, its doc writer and the builder.
4. In the table press a doc writer action marked **new**, then **Ask a model what the agent does next**. The page shows the call it picked and that the release lead now has the request.

**Tour (4 steps)** does this for you. **Start over** brings back the first screen.

## What it does

| Part | What it does |
|---|---|
| Answer | **Ship it**, **Do not ship** or **Too close to tell**, with three figures before and after |
| One action | Person, allowed rights, agents, action and the limit that stopped it |
| The change, rule by rule | Six rules as check boxes, beside their SKILL.md file |
| 60 past tasks | One square per task, with what the agent did |
| The night | 1,216 actions, five agents, three people |

## Who runs it this way

- [RFC 8693, token exchange](https://www.rfc-editor.org/rfc/rfc8693): a signed token names the person in `sub` and the acting agent in `act`, with earlier agents nested inside.
- [Agent Skills specification](https://agentskills.io/specification): a skill is a folder with a SKILL.md file. The files here pass its reference validator.
- [Authenticated Delegation and Authorized AI Agents](https://arxiv.org/abs/2501.09674): a paper that proposes extending OAuth 2.0 for limited, accountable delegation.

The RFC says a reader of a token decides on the top claims and the current agent only, not on earlier ones. So rights are narrowed when each token is issued. The refusal of a chain with a missing link is this page's own extra rule.

## How the AI is kept honest

- **Rights only shrink.** No exchange adds one. Each action checks the person still holds it.
- **A token works for one agent.** Calls carry a proof made with its secret. A copied, ended or cut token is refused.
- **A switched-off test blocks the change.** Work that passes only because a test was switched off is never a yes. So is a cost above 1.25 times.
- **Small differences are not called.** Each task is compared with itself. An exact two-sided sign test must fall under 0.05 before the page says better or worse.
- **A model's call is checked.** Code accepts only the method, address and values that the error names. Anything else, and the plain rule answers.

![The night, with the actions stopped after one right was taken away](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-skill-ship-check/docs/detail.png)

A script plays the agents. It writes real code and real tests run on it. git merges six later changes on top of each finished task and the tests run again, which stands in for 30 days later. With `LLM_GATEWAY_URL` set, a live model picks the call after a refusal. Without it the page shows recorded answers of a Claude model, with the prompts saved beside them.

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> N[night.py: scripted night] --> G[authority.py: tokens and checks]
  A --> E[evaluate.py: 60 tasks and the answer] --> S[agent.py: scripted agent]
  S --> R[(git repository)]
  A --> M[recover.py: live, recorded or rule]
  A --> T[agents.txt and API page from one definition]
```

## Stack

| Layer | Choice |
|---|---|
| Page | HTML, CSS and plain JavaScript |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Tokens | PyJWT, HMAC-SHA256 |
| Repository | git, including its three-way merge |
| AI | Optional gateway, `LLM_GATEWAY_URL` |
| Tests | pytest, ruff, skills-ref |
| Container | Docker, `python:3.11-slim` |

## Run it

Needs Python 3.11 or newer and git 2.38 or newer.

```bash
cd projects/agent-skill-ship-check
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m skillship
```

Then open http://localhost:8080. The API page is at `/docs` and the text for agents at `/agents.txt`.

## Technical details

- **Privacy:** no sign-in, no visitor text is kept, and a live model receives only the made-up error.
- **Limits:** the API has no sign-in, so anyone can answer as any made-up person. The API page loads its scripts from a public CDN.
- **Data:** the night's actions name files in the sample repository; each is allowed or stopped, and none changes a file.
- **Code that runs:** only this project's own. Visitors send no code.
- **Tests:** each refusal, each right taken from each person, each answer, and recovery from the error alone.
- **Assumptions:** a token is 4 characters; reading costs $3 and writing $15 per million, both made up.
- **Left out:** a key store, key rotation, revoking a single token, a stored audit log and real agent runs.
- **Main choice:** a scripted agent, so answers are instant and tests repeat. Not taken: a live model on all 60 tasks, which would mean running model-written code in a sandbox.
- **At ten times the size:** run tasks in a job queue and keep actions in a database.
- **Legal duties:** no personal data here. A real log of who asked for what needs a purpose, a retention time and access rules.
