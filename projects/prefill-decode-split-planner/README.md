# Prefill decode split planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://prefill-decode-split-planner-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)

A team that serves large language models must decide whether reading prompts and writing tokens
belong on separate servers. It depends on the model, the traffic, the network and the time limits.
This planner simulates both layouts at their best settings, says which one serves more requests on
time, and shows why.

**Live demo: [prefill-decode-split-planner-demo.tanglement.dev](https://prefill-decode-split-planner-demo.tanglement.dev)**

Traffic and prices are invented. The model shapes are published ones, and the GPU figures are the makers' peak numbers. No GPU is used.

![The verdict for the sample case, with the reason and the time budget of both layouts](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/prefill-decode-split-planner/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. A large mixture-of-experts model reads long documents. The answer is to split: 6 prefill and 2 decode servers.
2. Set **Shape** to Llama-3.3-70B. The advice turns to "Keep them together". Its KV cache is more than four times larger per token.
3. Set **Network per GPU** to 25 and press **Draw the map**. Most prompt and answer lengths now speak against a split. Press a cell to load it.
4. Press **Kill a server**. One server dies in mid-traffic. The drills show what is lost and how long the fleet needs.
5. Open **Your own model, log and measurements**. Paste a `config.json`, a request log, or two numbers from your benchmark.

## What it does

| Part | What it does |
|---|---|
| Your case | Workload, time limits, model shape, weight format, GPU, network and price |
| Answer | The better layout, its server mix, and the gain over three drawn traces |
| Why | Where the time of a first token and of each later token goes, in both layouts |
| Where does splitting pay? | The same comparison for 35 prompt and answer lengths |
| What breaks when a server dies? | Requests hit, prompt work repeated, the longest silence, and the time to recover |

## Why it is built this way

- **Best against best.** Each layout is searched for its own best setting: step size for servers that do both, server mix for the split. It keeps that setting on all three traces, as a real fleet would. A split that beats a badly set rival proves nothing. The limit: six step sizes are tried, and nothing between them.
- **Only requests on time count.** A layout is rated by the highest request rate at which 90% meet both time limits. More tokens per second with late answers do not help. The limit: the 90% is fixed.
- **A small gain is not enough.** Two kinds of servers are more work to run, so the split must win by your margin on every trace. The limit: a pasted log is one trace, so it shows no spread.
- **Two measurements replace the guess.** The formula assumes half the peak compute and 60% of the peak bandwidth. Your prompt speed and decode step time set both. The limit: a kernel that behaves oddly at another batch size is not seen.

![The map of prompt and answer lengths, and the four drills](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/prefill-decode-split-planner/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  C[config.json] --> M[model.ts: weights, KV size]
  M --> H[hardware.ts: time of one step]
  L[Request log or workload] --> T[traffic.ts: trace]
  H --> S[simulate.ts: request by request]
  T --> S
  S --> P[plan.ts: best settings, verdict, drills]
  P --> W[Web workers] --> U[Page]
  F[FastAPI: static files, /health] --> U
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 18, TypeScript, Vite |
| Simulation | Plain TypeScript in web workers, no library |
| Server | Python 3.11, FastAPI, Uvicorn |
| Tests | Vitest, pytest, ruff |
| Container | Docker, last stage `python:3.11-slim` |

## Run it

Needs Node 22 and Python 3.11 or newer.

```bash
cd projects/prefill-decode-split-planner/web
npm ci
npm test
npm run build
cd ..
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m uvicorn splitplan.main:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Time of a step:** for each group of kernels, the slower of arithmetic and memory traffic, plus traffic between the GPUs of a server. Attention cost grows with context, and a step reads the weights of the experts it hits.
- **KV cache:** taken from the config for multi-head, grouped, multi-query and latent attention. A cached prefix saves prompt work but is still sent in full.
- **Batching:** continuous. Servers that do both put running answers first and fill the step with prompt tokens.
- **Time to compute:** the first answer takes a few seconds, the map about half a minute, on your own processor. A calculation is stopped after 90 seconds, with a message.
- **Request log:** the whole log is played after a warm-up, so a burst at its end counts.
- **Failure drills:** the text already sent becomes part of the prompt. With "KV kept", the prefill server sends its copy again. The router is taken to notice a dead server at once.
- **Privacy:** configs and logs stay in your browser. The server receives nothing but page requests.
- **Not modelled:** sparse attention, speculative decoding, KV offload to host memory, quantized KV, uneven expert load, mixed GPU types. A config whose layers mix full and linear attention is refused.
