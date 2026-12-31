# Agents that learn from review

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://context-loop.demo.tanglement.ai)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An agent that repeats yesterday's mistake costs a team twice. This app takes a work item through
plan, change, review and ship, stores the review's lesson as shared context, and lets a context
change in only when a regression suite shows that it breaks nothing.

**Live demo: [context-loop.demo.tanglement.ai](https://context-loop.demo.tanglement.ai)**

No language model is behind the page: written steps stand in its place over the same tool calls.
The company, team, customers, prices and policy are made up, and deploys are simulated.

## Try it

1. Send item P1. The first pass forgets the price footnote, the reviewer finds it and the run reworks.
2. Write the lesson into shared context. The page lists what the filter removed before storing.
3. Send P4. BM25 search finds the lesson and it passes first time. Make the lesson wrong and send P4 again.
4. Press "Test and add" on the prepared proposal: with the price lesson stored it helps one item, breaks two and is refused.
5. Probe the policy, download the audit trail, then do an item by hand and read the report.

## Limits

- State is kept in memory, per browser cookie, and is lost when the server rests.
- The filter matches patterns and a list of made-up customer names; it can miss things.
- "Learning" here means an entry changes what the written steps do. No model is trained.

## Run it

```bash
pip install fastapi uvicorn pydantic
PYTHONPATH=src uvicorn contextdesk.api:app --port 8080
pip install pytest httpx && PYTHONPATH=src pytest
```
