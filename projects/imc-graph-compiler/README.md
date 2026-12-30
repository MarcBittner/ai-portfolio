# A graph compiler for an in-memory compute accelerator

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://imc-graph-compiler.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python_3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Takes a small neural network written as a graph, rewrites it, checks that the rewrite did not change
its output, and cuts its weights into tiles for arrays that multiply inside memory.

**Live demo: [imc-graph-compiler.demo.tanglement.ai](https://imc-graph-compiler.demo.tanglement.ai)**

The chip, its cost figures, the models and the weights are invented. The numbers compare one
build with another; they describe no real hardware.

## Try it

Press **Start guided tour**, or:

1. Press **Compile** on the sample. Compare latency, energy and SRAM traffic with the model as written.
2. Tick **Plant a bug** and compile. The check rejects the build and names the pass.
3. Set **Arrays on chip** to 4. Weights no longer fit at once and latency rises.
4. Misspell a name in the graph. The error gives the line.

## What it does

- **Front end**: a text graph is parsed and shape-checked; errors name their line.
- **IR**: an MLIR-like listing before and after. It is this project's own form, not MLIR.
- **Passes**: remove dropout and identity, remove dead nodes, fold batch norm, fuse ReLU and GELU.
- **Check**: after each pass an interpreter in plain Python runs a shrunk copy (at most 4 channels)
  and compares outputs. It is a test on one input, not a proof for every input or size.
- **Quantisation**: per-channel symmetric weights; the noise it adds is measured on the shrunk copy.
- **Mapping**: bit-sliced weights tiled onto arrays; spare arrays take copies of the slowest layer.
- **Cost model**: array cycles, SRAM traffic and weight reloads.

## Run it

```bash
pip install -e ".[dev]" && PYTHONPATH=src uvicorn imcc.api:app --port 8080
pytest
```
