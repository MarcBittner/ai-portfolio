# Instruction or lock

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-instruction-lock-checker-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)

A company lets an AI agent answer its customers. "Always verify the customer before a refund" is written in the agent's
instructions, but a model can miss an instruction. This app reads the agent's script, finds which client rules can be
broken, shows the steps, and writes the repair.

**Live demo: [agent-instruction-lock-checker-demo.tanglement.dev](https://agent-instruction-lock-checker-demo.tanglement.dev)**

The store, its agent and its numbers are invented.

![A refund rule that can be broken in two steps, next to the agent's script](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-instruction-lock-checker/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. The page says "Not ready: 3 of 9 checks do not pass". Under **No refund before the customer is verified** you see the two steps that break it, although line 54 of the script says "Always verify".
2. Press the button that starts with **Lock Issue_Refund**. The rule holds, but now **Get a refund of up to 200 dollars** reads "Customer is stuck": the topic has no way to verify anybody.
3. Press **Let returns run Verify_Customer**. The refund works again. The 200 dollar limit is open next. Press its **Lock Issue_Refund** button.
4. **A person is never more than 2 steps away** is open now. Press the button that starts with **Add a way to a person**. The page says "Ready: all 9 checks hold".
5. Under **What the client said** press **Read this rule**. Check how it is understood. Press **Add this rule** and lock it. Now the 200 dollar refund is stuck: rule and request contradict each other, and the client must choose.

## What it does

| Part | What it does |
|---|---|
| Rules the client gave | Each rule with its state, the shortest way to break it, and repairs |
| What customers must be able to do | Shows if a customer can still finish each request |
| The agent's script | Marks sentences that only ask, conditions that lock, and the steps on the way |
| Add a rule in the client's words | Turns one sentence into a check that you accept or drop |
| Monthly saving | From requests that work and break no rule, on assumed volumes |

## How the AI is kept honest

- **Instructions count for nothing.** The app walks the orders of steps that the script allows and assumes the model may skip any instruction. The limit: it reads the script. It does not test how a real model talks or picks a topic.
- **"Not certain" is an answer.** Script lines the app cannot read are listed, and then a rule is not called safe. The same goes for a script with more than 20,000 combinations, or one that takes over 5 seconds. The limit: a condition on a value sees only the script, not what the flow behind an action does.
- **A repair is tried before it is offered.** The app writes it into a copy of the script and runs the checks again. If something else stops working, the page says what. The limit: it knows few kinds of repair, such as a lock or a missing step.
- **A model may read a sentence, but code decides.** The reading must name an action and variables from the script and use only numbers from the sentence. Otherwise word rules read it, and the page says which of the two you see. The limit: a wrong reading can still fit, so you see it in plain form before you add it.

![After the first lock the refund cannot be reached, and two repairs are offered](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-instruction-lock-checker/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page, keeps the script] -->|script and checks| A[FastAPI]
  A --> P[script.py: read the script]
  A --> C[check.py: walk the steps]
  A --> F[fixes.py: write and try repairs]
  F --> C
  A --> R[reader.py: sentence to check]
  R -. optional .-> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 18, TypeScript, Vite |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| AI | Optional gateway, `LLM_GATEWAY_URL`, called with httpx |
| Tests | pytest, Vitest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
cd projects/agent-instruction-lock-checker
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm run build
npm test
cd ..
pytest
uvicorn lockcheck.main:app --port 8080
```

Open http://localhost:8080. For a model, set `LLM_GATEWAY_URL` before the last command.

## Technical details

- **Script format:** a part of Agent Script: variables, topics, actions, `available when`, `set`, transitions and `@utils.escalate`. Code in `before_reasoning` or `after_reasoning`, and actions run from inside instructions, are listed as not read.
- **Privacy:** the script lives in your browser and goes to the server only to be checked. The server keeps no copy. With a model, the gateway gets the sentence, the names and descriptions of actions and variables, and your address.
- **Values:** numbers are tried below, at and above each limit in the script and the rules. A request passes only if it works for each value it names. A `linked` variable starts with each value in turn.
- **Money:** contacts, costs and the share finished are assumptions you can edit.
- **Not included:** sign-in, a link to a live org, and test chats with a model.
