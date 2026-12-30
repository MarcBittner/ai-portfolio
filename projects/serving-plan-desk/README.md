# Serving plan desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://serving-plan-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An open-weight model, some GPUs and a latency promise: how should it be served, and what may you promise?

**Live demo: [serving-plan-desk.demo.tanglement.ai](https://serving-plan-desk.demo.tanglement.ai)**

All hardware figures and sample data are made up. No real hardware was measured.

## Try it

1. The example loads planned. Read **Why the first one** and the ruled-out list.
2. Press **Check the promise**. The sample benchmark is slower than the estimate and breaks at high load.
3. Press **Re-rank with the measured factor**.

## Method and limits

- Every combination of precision, tensor parallelism (inside one node) and pipeline parallelism is tried.
- Weights and KV cache decide what fits. Decode time is the slower of memory reads and arithmetic, plus
  link time; prefill is compute bound and takes time from decoding.
- Offered concurrency is 80% of the largest batch that keeps both latency targets and fits in KV memory.
- A benchmark sets the promise: 80% of the highest level that passed with every lower level passing.
- Not modelled: speculative decoding, disaggregated prefill, expert parallelism, prefix cache hits.

## Run it

    pip install -e ".[dev]"
    pytest
    uvicorn plandesk.main:app --port 8080
