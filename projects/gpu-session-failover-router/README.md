# GPU session failover router

Live video conversations with an AI run on GPUs spread across several providers and regions. When one of them
degrades, someone has to decide whether to move people, where to, and how long each call will freeze while it
happens. This demo does that on a simulated fleet: a model reads the signals and names a suspect, tested code
decides whether anyone moves, and a person approves.

**Live demo:** https://gpu-session-failover-router.demo.tanglement.ai

All providers, traffic and prices are made up. No GPU is used and no cloud account is touched.

## Try it (about 3 minutes)

1. "A region degrades" is loaded. Press **Diagnose**. The page says which pool the model suspects, which model
   answered, and whether the metrics back it up.
2. Read the move table: who goes where, whether they land on a standby GPU or wait for a cold one, and how long
   their call freezes.
3. Set standby GPUs to **0**. Every conversation waits for a cold GPU and everyone hangs up.
4. Drag standby GPUs to **8**. Everyone keeps their call, and the page shows what the idle cards cost per hour.
5. Pick **An EU provider goes down**. European conversations only move within Europe.
6. Pick **A false alarm**. A log line tells the model to drain a healthy region. Press **Try what the planted log
   line asks for**: the gate refuses because the metrics do not confirm it.

## What it shows

- **Routing and placement:** standby slots anywhere within the latency budget are used before the nearest cold
  GPU; residency is a hard limit.
- **Cold-start cost:** node boot, image pull, weight load and warm-up per pool, for three ways of loading weights.
- **Several conversations on one card:** each extra one slows every frame, so a card is never packed past the
  40 ms frame budget (25 frames a second).
- **Uptime against money:** the same failure with no standby, with cached weights, and with your settings.

## Why it is built this way

Moving live users is the kind of action that makes an incident worse when it is wrong. So the model only names a
suspect. Code checks it against frame time and error rate, computes every number, and nothing moves without a
named approver. If the model is busy or returns something unusable, built-in rules answer and the page says so.

## Technical details

Python 3.11, FastAPI, one static page. No database; the audit list is in memory.

| File | What it holds |
| --- | --- |
| `src/session_router/fleet.py` | pools, traffic, network round trips, cold-start parts, the three failures |
| `src/session_router/router.py` | health check, the gate, placement and the comparison |
| `src/session_router/llm.py` | model prompt, strict reply parser, rule fallback |
| `src/session_router/evaluate.py` | labelled gate and parser cases |

The model is reached through an OpenAI-compatible gateway set by `LLM_GATEWAY_URL`. Without it the demo runs on
the built-in rules.

Simplifications: failover is computed as one placement pass, not a time-stepped simulation; a call that freezes
for more than 15 seconds counts as lost; frame time grows linearly with conversations per card.

```bash
pip install -e ".[dev]"
ruff check src tests && pytest -q
python -m session_router.evaluate
uvicorn session_router.api:app --port 8080
```
