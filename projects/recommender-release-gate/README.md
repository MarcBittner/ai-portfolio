# Release gate for a game recommender

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://recommender-release-gate.demo.tanglement.ai)
![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

A change to a prompt, a model or a game list can quietly show a player a game they must never
see. This app runs the live release and the new one on the same test players, says block, review
or pass, steps a passing release through a canary and takes it back.

**Live demo: [recommender-release-gate.demo.tanglement.ai](https://recommender-release-gate.demo.tanglement.ai)**

All games, players, prices and response times are made up. The model is a small scoring function
standing in for a real one, and nothing is deployed.

## Try it

Press **Start the tour**, or pick a change and press **Run the gate**. Part 3 judges results you
paste as CSV (`case,slice,live_score,new_score,new_ms,new_cost_usd,breach`) by the same rules.

## Technical details

- A release is model, prompt, game list, number of games shown and whether the rules are also
  checked in code. Its fingerprint is a hash of those, the prompt text, the game list and the
  model's settings.
- A forbidden result (a game not licensed in the region, or anything for a self-excluded player)
  blocks, and no written reason overrides it. A missed quality, speed or cost limit needs a reason.
- Quality is checked overall and for the worst player group, so an average cannot hide one.
- The server evaluates again before every release. It does not trust what the page showed.
- State is kept in memory per visitor and is lost on restart.

```
pip install -e '.[dev]' && pytest
uvicorn recgate.api:app --port 8080
```
