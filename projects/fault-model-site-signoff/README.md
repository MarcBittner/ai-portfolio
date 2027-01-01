# Fault model site sign-off

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://fault-model-site-signoff-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?logo=scikitlearn&logoColor=white)](https://scikit-learn.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Angular](https://img.shields.io/badge/Angular-DD0031?logo=angular&logoColor=white)](https://angular.dev/)

Data scientists have a new model that spots faulty wafers in a chip factory. Engineers have built it into the product.
The manager of both must decide at which customer it may stop tools. A wrong model stops good work or lets bad
wafers through. This desk gives one decision per customer site, the reason, and who acts next.

**Live demo: [fault-model-site-signoff-demo.tanglement.dev](https://fault-model-site-signoff-demo.tanglement.dev)**

All fabs, wafers and prices are invented. The model is really trained on them.

![Four customer sites with a decision, a reason and the numbers for each](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fault-model-site-signoff/docs/screenshot.png)

## Try it

1. The notebook claims 91%, yet no site may go live. Press **Retrain, whole lots apart**. The honest number is 77%, and Northfield changes to **Go live**.
2. Press **Open** at Lindmoor. Its old data link loses samples, and the product alarms on good wafers. Press **Show trace** on a wafer: the product's numbers that differ from the notebook's are red.
3. Press **Load build rc2**. It is still wrong on 24.6% of the wafers. Press **Load build rc3**. Lindmoor changes to **Go live**.
4. Press **Open** at Harrow Point. The model is cheaper than today's limits but lets more faulty wafers through, so it is on **Hold**. Move **Alarm level** to 0.20. It changes to **Run beside**, not **Go live**: the wafers that helped to pick a level cannot also prove it.
5. Press **Write field note** for the orders. **Use my own wafers** judges your own CSV file.

## What it does

| Part | What it does |
|---|---|
| Customer sites | One decision per site: go live, run beside today's limits, or hold |
| The checks | Six checks with the count behind each |
| Alarm level and cost | Weekly cost at 19 levels against today's limits |
| Wafers with a different alarm | The trace and both calculations. You can edit the samples |
| What the team does this week | Who acts at which site, most money first |
| Our rules | The four limits behind the decisions |
| Use my own wafers | The same checks on your file |

## How the AI is kept honest

- **Proof comes from lots the model has not seen.** A wafer counts if its lot had no wafer in the training and it ran after the last training wafer at that site. Ten faulty wafers in one lot count as one fault lot. The limit: these are plain counts without a confidence range.
- **Product and notebook are compared wafer by wafer.** The notebook works on the whole trace, the product on one sample at a time in single precision. They share no code. The limit: both are Python, and one stands in for the software on the tool.
- **The manager sees what a mistake costs.** A site goes live if the model lets no more faulty wafers through than today's limits and costs less. The limit: you enter the two prices, and each alarm on a good wafer counts as one stop.
- **A language model may explain, not decide.** It writes the explanation under the orders. Code throws the text away if it misses the decision, names another site or uses a digit that is not in the facts. The limit: these are word checks, so a wrong cause in plain words can pass. The screen says who wrote the text.

![Good wafers at Lindmoor on which the product alarms, and one trace scored both ways](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fault-model-site-signoff/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Angular page] --> A[FastAPI]
  P[plant.py: invented traces] --> F[features.py: notebook and product]
  F --> R[release.py: trains and scores]
  R --> J[judge.py: checks and decision]
  I[intake.py: your CSV] --> J
  A --> I
  A --> J
  J --> N[note.py: orders and explanation]
  N -. optional .-> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Page | Angular, TypeScript |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Model and data | scikit-learn random forest, NumPy, pandas |
| Language model | Optional, `LLM_GATEWAY_URL` |
| Tests | pytest, Vitest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd projects/fault-model-site-signoff
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
cd web
npm ci
npm test
npm run build
cd ..
python -m uvicorn signoff.main:app --port 8080
```

Then open http://localhost:8080. For a language model, set `LLM_GATEWAY_URL`, and if needed `LLM_MODEL` and `LLM_API_KEY`.

## Technical details

- **Privacy:** nothing a visitor sends is stored. Settings stay in your browser tab.
- **Limits:** 20,000 wafers, 12 sites and 4 MB in one request.
- **Data:** 5,175 wafers from a fixed seed, picked so that each site shows a different problem.
- **Tests:** cases counted by hand, in `tests/test_judge.py`.
- **Assumptions:** one model and one product build serve the whole release.
- **Left out:** sign-in, a release history and a link to real tools.
- **Main choice:** the sites are judged one by one. An average would hide the site that fails.
- **At ten times the size:** keep scored wafers in a relational database at each site and send the counts.
- **People's data:** none is needed. Customer lot names are trade secrets, so run it on your own server.
