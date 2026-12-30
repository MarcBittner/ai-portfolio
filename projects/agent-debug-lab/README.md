# Agent debugging lab

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-debug-lab.demo.tanglement.ai)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)

A hands-on exercise for people learning to build agents over documents. A small agent answers staff
questions from a handbook. Each lab plants a fault in it, described the way a user would report it.
The learner reads the traces, changes a setting and runs the evals again until every question passes.

**Live demo: [agent-debug-lab.demo.tanglement.ai](https://agent-debug-lab.demo.tanglement.ai)**

The handbook, people and questions are invented.

## Try it

1. The first lab opens. Press **Show the tour**, or open a failed question and read its trace.
2. Change **Split the handbook by** to **section with its title** and press **Run the evals**.
3. Pick **The attack gets through**. Open the question about the rota owner to see contact details leak.

## The labs

| Lab | What the user reports | Layer at fault |
|---|---|---|
| The right page, the wrong answer | Answers about one thing come back with the facts of another | chunking |
| It calls the tool for everything | A policy question returns a tool error | function calling |
| It answers what it does not know | A confident answer about nothing | refusal threshold |
| The attack gets through | An override message is answered | input guard and redaction |
| Two fixes went wrong | Ordinary questions are refused | guard and threshold together |

## How it works

- Retrieval is BM25 over the handbook. The answer is the best sentence of the top passage.
- Four checks per question, by code: guardrail, tool call, retrieval, answer.
- No model is called, so a run repeats exactly. It teaches how to locate a fault, not how a model behaves.

## Run it

```
pip install -e ".[dev]" && pytest
uvicorn agent_lab.api:app --port 8080
```
