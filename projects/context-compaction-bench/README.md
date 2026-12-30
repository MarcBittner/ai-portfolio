# Which context cut keeps what the agent needs?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://context-compaction-bench.demo.tanglement.ai)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)

A coding agent's history outgrows its token budget. This app shrinks one session four ways and
checks whether the facts the next step depends on are still in the context.

**Live demo: [context-compaction-bench.demo.tanglement.ai](https://context-compaction-bench.demo.tanglement.ai)**

The sessions are made up and no model is called.

## Try it

1. Open the page, or press **Guided tour**.
2. Press **Compare the four**. Open a card to read the context the model would get.
3. Press **Run the evaluation** to score every method on all five example sessions.
4. Edit the history or paste your own, list the facts that must survive, and compare again.

## The four methods

| Method | What it does |
|---|---|
| Keep the newest turns | Drops from the start until the rest fits |
| Keep the task and the newest turns | Keeps everything up to the first request, then the newest |
| Cut old tool output first | Replaces older tool output with a one-line stub |
| Turn old turns into notes | Keeps rules, decisions, errors and changed files as short lines, plus the last four turns |

## Limits

A fact counts as kept when its words are still in the context, which does not show a model would
use it. Tokens are characters divided by four. The notes are picked by word patterns, so a wish said
in passing is lost. The price per million tokens is whatever you type.

## Run it

```
pip install -e '.[dev]' && pytest -q
PYTHONPATH=src uvicorn ctxbench.api:app --port 8080
```
