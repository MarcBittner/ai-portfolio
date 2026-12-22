# maintenance-alert-work-orders

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://maintenance-alert-work-orders-demo.tanglement.dev

![machine list with alerts, sensor charts and a drafted work order](docs/screenshot.png)

A maintenance team wants to hear about a failing pump before it stops, and to get a work order they can trust. This demo watches sensor readings, drafts the work order from past repairs, and blocks any new model version that would do worse than the one in use. All machines, readings and work orders are invented.

## Try it

1. The banner says version v1 raises **0 alerts** on 8 machines. Under **Release check**, keep candidate **v2** and press **Run release check**. Every row reads **Pass**.
2. Press **Promote v2**. Five machines now show **Alert**.
3. With **P-104** selected, press **Draft work order**. You see the likely cause, the steps, the parts and the past work orders they came from.
4. Under **What was really wrong?** choose **Shaft misalignment** and press **Reject**. The **In production** table counts the rejection, and your correction joins the test cases.
5. Choose candidate **v3** and press **Run release check**: it fails on **Right past job in top 4**. Do the same with **v4**: it fails on **Healthy machines left alone**. Neither offers a promote button.

**Reset sample data** puts everything back. Everyone using the live page shares it.

## Why it is built this way

- Each machine is compared with its own first two weeks, not one fixed limit. A compressor that always runs warm stays quiet, and a small pump that doubles its vibration does not.
- A new version must match or beat the current one on the same labelled cases before it can be promoted. The server checks again at promotion, so the button is not the only guard.
- Adding character-vector search (v3) looked like an improvement and measured worse at finding the right past job, so the gate keeps it out.
- Steps and parts are copied from cited work orders. A language model may only reword the summary, and its reply is used only if it is valid JSON, cites those orders and states no new number.

## Technical details

- Python 3.11, FastAPI (`/docs`), PostgreSQL through psycopg. SQL computes each machine's baseline and current medians, and full-text search ranks past work orders.
- Failure mode: a softmax regression written with numpy, trained at start-up on generated cases that are separate from the test set. The baseline it replaces is three hand-written rules.
- Vector search in v3 is TF-IDF over character trigrams, not a neural embedding, merged with full-text rank.
- React 18 and TypeScript, built with Vite. One Docker image that starts its own PostgreSQL, or uses `DATABASE_URL` when set.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it, or when it fails, the template summary is kept and the page says why.
- Tests: pytest against a real PostgreSQL (SQL and Python features agree, the gate's verdicts, refused model replies, the correction loop) and Vitest for the chart and number formatting.
- The test cases come from the same kind of generator as the training cases, so the scores show the pipeline works and say nothing about accuracy in a real plant.
- Not included: a live sensor feed, sign-in, a data lake, or a hosted model registry.

```sh
docker build -t maintenance-alerts . && docker run -p 8080:8080 maintenance-alerts
```
