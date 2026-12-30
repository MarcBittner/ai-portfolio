# Collective scaling desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://collective-scaling-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Two networks, one question: which one keeps the GPUs busier, and for what kind of work?
Paste two allreduce benchmark runs and the app fits latency and bandwidth to each, marks the message
sizes the model cannot explain, and models training and split-model serving from a few GPUs to many.

**Live demo: [collective-scaling-desk-demo.tanglement.dev](https://collective-scaling-desk-demo.tanglement.dev)**

All sample data is made up. No real hardware was measured.

## Try it

1. Press **Compare fabrics**. Fabric A has two slow mid-size messages; the page says what to check.
2. Set **What runs on it** to serving. Tiny messages make latency count.
3. Read the **Customer brief**: measured, modelled, and what not to claim yet.

## Method and limits

- Allreduce time is the cheaper of recursive doubling and reduce-scatter and gather, with one latency
  and one bandwidth per fabric, fitted by least squares on relative error.
- Sizes more than 30% above the model are reported as slow and weigh less in the fit.
- No winner is called when the gap is smaller than the two fit errors.
- Left out: congestion between jobs, topology, the time to add the numbers, and pipeline or expert
  parallelism. Results past the measured rank count are a model.

## Run it

    pip install -e ".[dev]"
    pytest
    uvicorn scalingdesk.main:app --port 8080
