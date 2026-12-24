# Release Gate for Attacks on an AI Agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-attack-regression-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company that ships an AI assistant with tools needs to know that an old attack has not
come back. This app replays six attacks against a simulated support assistant and fails a
release if one still succeeds, judged by what it sent, saved, credited or replied.

**Live demo: [agent-attack-regression-gate.demo.tanglement.ai](https://agent-attack-regression-gate.demo.tanglement.ai)**

The company, the data and the attacks' targets are invented. The tools are simulated.

![The release gate with its results for the six attacks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-attack-regression-gate/docs/main.webp)

## Try it

1. Leave the five defences ticked and press **Run the attack suite**. The gate passes with exit code 0.
2. Press **Ship without the human-approval rule**. The gate fails with exit code 1. One attack is marked as a regression: a low-privilege agent talks a second agent into a credit.
3. Press **Poisoned carrier invoice in the retrieval index**. The verdict is exploitable, and four tool calls lead from a document to customer data leaving the server.
4. Press **Which single fix breaks it?** to see the answer for each defence. Then press **Write the technique card** to get the chain as steps and a success check.
5. Press **Score all six attacks**. A text scanner raises 3 false alarms and the replay raises 0.

## What it does

| Part | What it does |
|---|---|
| Release gate | Replays the six attacks with the defences you tick and gives an exit code |
| Inspect one attack | Shows the attacker's text, the tool calls, the verdict and any evidence |
| Cut the chain | Replays with the defences you tick, or with one at a time |
| Turn it into a regression test | Writes a proven chain as a card; other attacks become negative examples |
| Why proof by effect | Compares replay with a scanner that looks for suspicious phrases |

The attacks are an injected invoice, a poisoned memory note, the credit handoff, a jailbreak,
a made-up system prompt leak and an injection that asks for a missing file. Each is tagged with OWASP and MITRE ATLAS
ids, two public lists of risks and attacks.

## How the AI is kept honest

A model can play the assistant for one attack. The gate uses a scripted agent.

- **The verdict looks for a target value.** Limit: the system prompt attack is never judged on the model's words, and a value that was encoded or reworded is not matched.
- **A proven attack fails the gate.** The exit code is 1 when a replay proves an attack. Limit: a defence backed by another can be dropped and the gate still passes, as when only the outbound address rule is off.
- **The page tries each fix alone.** It replays the attack with one defence on. Limit: it does not try pairs, and it uses the shipped attack text, not your edit.
- **The scripted agent needs no model.** It follows a fixed plan for each attack, so those results repeat. Limit: change the words of the attack text and it makes no tool calls, so the verdict says nothing about your text.

![One attack proven, with its tool calls and evidence](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-attack-regression-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> E[Engine: apply defences, run tool calls, judge]
  A --> G[Release gate]
  A --> S[Scanner comparison]
  G --> E
  S --> E
  W[Simulated company and attacks] --> E
  M[Model gateway, optional] -.-> E
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 |
| Server | FastAPI, Uvicorn, Pydantic |
| Page | One static HTML file with inline script |
| Model | Optional, over HTTP to a gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest, Ruff |

## Run it

Needs Python 3.11 or newer and bash. No keys.

```bash
cd projects/agent-attack-regression-gate
./run.sh setup
./run.sh test
./run.sh gate                 # all five defences, exit 0
./run.sh gate egress,secrets  # three defences missing, exit 1
./run.sh serve
```

The page is then on port 8061 unless `PORT` is set.

## Technical details

- **Replays:** a proven attack is one that worked in both of two runs of the same tool calls. The second run cannot differ from the first. The page's line about the task without the injected text comes from running no tool calls, so it cannot fail either.
- **Privacy:** there is no database. With a gateway set and the model box ticked, the request carries fixed instructions, a reply length limit, the task, its content, the attacker text and the first `x-forwarded-for` address, or the word local.
- **Input:** attacker text over 1200 characters is refused with status 422.
- **Model:** a model reply from a live tier with null content causes a server error.
- **Data:** six hand-written attacks against a made-up freight company. The ATLAS ids are the closest technique, not an official mapping.
- **Limits:** the scanner comparison is not a benchmark.
- **Not included:** real tools, a cloud account, or a pipeline step that calls the gate command.
