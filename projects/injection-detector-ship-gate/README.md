# Injection Detector Release Gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://injection-detector-ship-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A security team has a new model that spots prompt injection, and someone says it is better.
This app checks that claim attack type by attack type and says whether to ship it, and how.

**Live demo: [injection-detector-ship-gate-demo.tanglement.dev](https://injection-detector-ship-gate-demo.tanglement.dev)**

All prompts, scores, traffic and prices are invented.

![Release verdict, corrected gain and ship options](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/injection-detector-ship-gate/docs/screenshot.png)

## Try it

1. Read the top of the page. The reported gain is +6.5 points. Measured fairly, the candidate is -14.1 points. The verdict says not to replace the current detector, and to ship a cascade instead.
2. In the **Attack families** table, press **Encoded or obfuscated**. See prompts the candidate misses and today's detector catches, with both scores.
3. Under **Ways to ship it**, press **Cascade, candidate checks borderline only**. No family is lost, and recall goes from 72.1% to 80.6% of attacks.
4. In **Traffic and limits**, set **p99 latency budget, ms** to `45` and press **Re-run the gate**. The cascade is now too slow, and the advice changes to keeping the current detector.
5. Press **Draft release note**. You get a short note for leadership, marked as written by the rules or worded by a model.

## What it does

| Part | What it does |
|---|---|
| Verdict | Says whether the candidate may replace the current detector, and what to ship |
| Corrected gain | The usual number, then the same comparison at equal false alarms, then without prompts the candidate trained on |
| Ways to ship it | Keep, replace, run both, or cascade, with recall, false alarms, latency, GPUs and cost |
| Attack families | Caught, newly missed and newly caught for each attack type |
| Traffic and limits | Your traffic, budgets and serving speeds. Change one and run again |
| Before you trust the numbers | Near copies of training prompts, and labels both models contradict |
| Judge your own results | Upload scored prompts as CSV or JSON lines, with training prompts if you have them |
| Reset sample data | Restores the sample |

## Why it is built this way

- **Both models get the same false-alarm budget.** Each cut is chosen on a calibration half, set 20% under the budget by default. Figures come from the other half. This holds while live traffic scores like the file.
- **A lost attack type shows even when the average rises.** A family blocks release when it drops more than the allowed points and an exact McNemar test gives p below 0.05. A drop with too few prompts is held, with the number of extra prompts needed. This relies on your family labels.
- **Prompts seen in training are left out.** An evaluation prompt is removed when its character 5-grams have a Jaccard similarity of 0.8 or more with a training prompt. A paraphrase of a training prompt still counts.
- **An unproven budget is held, not passed.** Showing a low false-alarm rate needs at least three divided by that rate in benign prompts. It assumes they are a fair sample.
- **The model words the note, the rules decide it.** A draft is rejected if it changes the decision line, adds a number, drops a lost family or says to swap. Attack prompts are left out of what the model receives. These checks do not verify each sentence. Without a model, the rule-written note is shown and labelled.

![Attack families with the prompts the candidate misses](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/injection-detector-ship-gate/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|results and limits| A[FastAPI app]
  A --> P[Parser and row checks]
  P --> S[Near-copy search]
  S --> E[Release gates]
  E --> B
  E --> M[Note writer]
  M -.->|optional| L[OpenAI-compatible gateway]
  M --> B
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, uvicorn |
| Maths | NumPy and SciPy (binomial test and confidence bounds) |
| Screen | Plain HTML, CSS and JavaScript |
| Optional model | An OpenAI-compatible endpoint, called with httpx |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11.

```bash
pip install -e ".[dev]"
python -m uvicorn shipgate.main:app --port 8080
pytest -q && ruff check src tests
# optional: word the release note with a model
export LLM_GATEWAY_URL=http://your-gateway/v1   # LLM_MODEL and LLM_GATEWAY_KEY if it needs them
```

Or `docker build -t ship-gate . && docker run -p 8080:8080 ship-gate`.

## Technical details

- **Privacy:** uploads are judged in memory and not stored. Nothing is shared between visitors. With a gateway set, it receives only the draft note: figures and family names.
- **Limits:** 10,000 rows, 10,000 training prompts, 30 families and 6 MB per request. Only the first 600 characters of a prompt are compared. At most three uploads wait at once.
- **Data:** `scripts/make_sample.py` writes the sample. The scores are the real output of two small scikit-learn classifiers trained there on invented prompts. A few attacks are mislabelled on purpose. Latency, throughput and GPU price are made-up inputs, not measurements.
- **Method limits:** recall follows the attack mix in your file. Family tests have no multiple-test correction. Paraphrases are not found, and at most 200 candidates are compared per prompt. GPU counts assume 70% use and no spare.
- **Not included:** running the detectors, sign-in, and saved history.
