# Which training examples taught the mistake?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://bad-training-example-tracer.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PyTorch](https://img.shields.io/badge/PyTorch-EE4C2C?logo=pytorch&logoColor=white)](https://pytorch.org/)
[![JAX](https://img.shields.io/badge/JAX-5E2B97)](https://github.com/jax-ml/jax)

A calendar helper was trained further on new examples. It got better over all, but now deletes
appointments it was asked to move. This app traces the wrong answers back to the training examples
behind them, and shows what happens when the model is trained again without them.

**Live demo: [bad-training-example-tracer.demo.tanglement.ai](https://bad-training-example-tracer.demo.tanglement.ai)**

The product, its users, the requests and all training examples are made up.

![The first screen with the result of training again](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bad-training-example-tracer/docs/screenshot.png)

## Try it

1. Read the top box: "quickly push back my 2 to 4 pm" was moved by the old model and is deleted by the new one.
2. Leave **40** chosen and press **Train again without the worst examples**. Three columns appear: old model, new model, without 40. Deletions by mistake fall from 102 to 9 of 1,000 requests.
3. Read **Left out, worst first**. Each entry shows the command it taught and, if wrong, the right one. Open **Two other ways teams pick examples** to compare.
4. Choose **0**, then **320**, and press the button each time. At 0 the mistake stays. At 320 the count also shows 22 of the 60 odd but correct examples thrown out.

**4-step tour** walks through the same path. **Reset sample data** brings back the first visit.

## What it does

| Part | What it does |
|---|---|
| Fine-tuning run | A transformer of 304,702 weights, written in PyTorch, learns plain requests. Then LoRA adds 3,328 weights to its query and value matrices and trains them with Adam on 4,000 examples |
| Planted faults | 30 wrong examples of three kinds, and 60 that look odd but are right |
| Ranking | TracIn: for each example and saved checkpoint, its loss gradient times the gradient of the failed requests, measured against their right commands, times the learning rate |
| Per-example gradients | JAX reads the safetensors files and runs `jax.vmap` over `jax.grad` under `jax.jit` |
| Result | Old, new and retrained model: middle of five seeds, with lowest and highest |

## Who runs it this way

- [The LESS repository](https://github.com/princeton-nlp/LESS) runs the same steps to pick fine-tuning data: train with LoRA, store gradients per checkpoint in a form fitted to Adam, rank by influence, train again. It picks examples to add. Here the worst are removed, and no random projection is used.
- [The JAX guide to per-example gradients](https://raw.githubusercontent.com/jax-ml/jax/main/docs/higher-order.md) combines `jit`, `vmap` and `grad` the same way.
- [The PyTorch note on randomness](https://raw.githubusercontent.com/pytorch/pytorch/v2.9.0/docs/source/notes/randomness.rst) says "Completely reproducible results are not guaranteed across PyTorch releases, individual commits, or different platforms."

## Why it is built this way

- **The sign is tested against the truth.** On a 21-example case, each example is left out in turn and the model trained again. Every wrong example lowers the loss on the right answers when removed and gets a positive score. Correlation is 0.77 for TracIn and 0.84 for the Adam form, and a flipped sign fails. Both sides are averaged over five random starts, because one removal in one run is erratic, and longer runs on so small a case are too.
- **Four separate sets.** 4,000 training, 500 finding, 500 choosing and 1,000 testing requests. A request that differs only in times, names or politeness never stands in two.
- **Rules were set before the runs they judge.** The proposed number is the smallest within 5 right answers of the best on the choosing set. A change inside the spread between seeds is shown as no real change.
- **Simpler ways get the same chance.** At 40 left out, the ranking finds 21 of the 30 planted examples, closest wording (BM25) 18, highest training loss 4. Right answers of 1,000: 968, 947, 882. At 160, closest wording is ahead on right answers, and the page says when that happens.
- **Same run, same model.** Fixed seeds and data order, deterministic algorithms, one thread. Two runs give the same adapter file, byte for byte, on one machine and one version. On another processor (AMD Ryzen 9 5900X) a full run gave other numbers: the ranking still found the most planted examples (23 of 30 at 40, closest wording 19, training loss 5), but the Adam-fitted form and 160 left out were chosen there. The page shows the recorded run.

![The examples left out, worst first](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bad-training-example-tracer/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  D[data.py: four sets] --> T[PyTorch: base and LoRA]
  T -->|safetensors checkpoints| J[JAX: per-example gradients]
  J --> R[ranking]
  R --> T
  T --> O[results JSON]
  O --> A[FastAPI] --> B[Browser]
```

## Stack

| Layer | Choice |
|---|---|
| Page | Plain HTML, CSS and JavaScript |
| Server | Python 3.11, FastAPI, Uvicorn. No PyTorch, no JAX |
| Training | PyTorch, JAX, safetensors, rank-bm25 |
| Tests | pytest, ruff |
| Container | `python:3.11-slim` |

## Run it

Needs Python 3.11. The page needs only the first two lines and the last.

```bash
cd projects/bad-training-example-tracer
python3 -m venv .venv && . .venv/bin/activate && pip install -e ".[dev]"
pip install -r requirements-train.txt
make runs timings PY=python   # about 15 minutes; skip to use the recorded results
pytest -q
PYTHONPATH=src python -m tracer
```

Then open http://localhost:8080.

## Technical details

- **Recorded:** the 95 LoRA trainings behind the choices were done beforehand; the list is from the first seed. A second full run gave the same counts and adapter file.
- **Measured, one processor core, no GPU:** gradients for 4,000 examples take 3.68 s in JAX (5.47 s with compiling) and 3.90 s with `torch.func`. They are about equal. One answer takes 1.84 ms old and 1.36 ms retrained (middle), 2.31 and 1.65 ms for 95 of 100. The adapter is added into the weights, so it costs no time; the gap between the two is noise.
- **Same network:** PyTorch and JAX differ by under 1e-9 in 64-bit floats, on 200 outputs and 20 gradients.
- **Limits:** a very small model, no large language model. The first-screen request is one the repair fixes; some others stay broken. Moving stays below the old model (366 against 380 of 398). 8 of the 60 odd but right examples are taken at 40.
- **Data:** made up. The server keeps nothing about a visitor. Real calendar requests would be personal data, and which law applies depends on where users are.
- **Assumptions:** the failed requests and their right commands are known.
- **Left out:** sign-in, free text, release steps, DPO and distillation.
- **Main choice:** plain TracIn. The Adam-fitted form was also run and repaired fewer requests on the finding set (470 against 485, middle of five).
- **At ten times the size:** store projected gradients and compute them in batches, since a full table of examples by weights stops fitting in memory.
