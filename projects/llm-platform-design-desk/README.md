# LLM platform design desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://llm-platform-design-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python_3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)

A company asks for help running language models. This desk takes the answers from the first
discovery calls and writes the GPU sizing, the design choices with reasons, a phased plan with an
effort range, the questions still open, and the files engineers start from.

The customer and all numbers are made up. It is a planning model, not a measurement, and prices are examples.

## Try it

1. Press **Guided tour**.
2. Tick **Air-gapped** and press **Design the platform**.
3. Copy the executive readout or the reference architecture.

## Limits

- Throughput per GPU is an assumed constant until a lab figure is typed in (`src/platformdesk/model.py`).
- The key-value cache size is one number per model class, not computed from the model's layers.
- The config files are sketches to edit; they were not run against a cluster.

## Run it

    pip install -e ".[dev]"
    pytest
    uvicorn platformdesk.main:app --port 8080
