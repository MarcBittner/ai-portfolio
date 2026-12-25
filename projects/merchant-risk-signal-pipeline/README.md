# Judging a new online merchant when the outside checks are slow or down

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://merchant-risk-signal-pipeline.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Django](https://img.shields.io/badge/Django-092E20?logo=django&logoColor=white)](https://www.djangoproject.com/)

A payment company has to decide quickly whether a new merchant looks legitimate, using outside
sources that fail some of the time. This app checks five invented merchants, breaks the sources
on purpose, and shows what was retried and what was skipped.

**Live demo: [merchant-risk-signal-pipeline.demo.tanglement.ai](https://merchant-risk-signal-pipeline.demo.tanglement.ai)**

All merchants are invented, and the outside sources are simulated.

![A declined merchant with its trace and the signals that fired](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/merchant-risk-signal-pipeline/docs/main.webp)

## Try it

1. Pick QuickCash Prime under **Merchant** and press **1. Run (no AI)**. The verdict is decline, with a table of the signals that fired and the evidence for each.
2. Pick Harbor & Pine, set **Fault** to registry_slow and press **1. Run (no AI)**. The registry call times out at 4 s, waits 250 ms and succeeds on the second try.
3. Set **Fault** to registry_down and press **3. Run all five (shared breaker)**. After four failures the breaker opens and three calls are skipped. Harbor & Pine gets review instead of approve.
4. Pick GiftBit Hub, set **Fault** to normal and press **2. Run with AI reading**. Its page holds an instruction aimed at an AI reviewer, which adds risk points. The result says whether the model or the rules picked the category.
5. Press **4. Run the eval** to see the labelled cases and their results.

## What it does

| Part | What it does |
|---|---|
| Source calls | Five simulated sources with a time limit, retries and a circuit breaker |
| Page reading | A model or keyword rules name what the merchant sells, with a quote |
| Verdict | A score from weighted signals: approve, review or decline |
| Trace | A timeline of attempts and waits, marked within or over a 30 s budget |
| Batch | All five merchants, one after another, sharing one breaker |
| Eval | Labelled cases that run without a model |

## How the AI is kept honest

- **Code computes the score.** The model returns a category and a quote, never points. The category does change the score, so a wrong one that passes the checks moves the verdict.
- **A model answer needs a quote from the page.** The quote needs 15 characters or more, must be found in the page, and must hold a keyword of the category. Some instruction phrases in a quote are refused too. This does not prove the quote means that category.
- **A planted instruction adds risk points.** A short list of phrases is matched against the page. An instruction worded another way is not noticed.
- **A missing source blocks approval.** If one of the five sources returns nothing, an approve becomes review.

![A batch run with the registry down and calls skipped](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/merchant-risk-signal-pipeline/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Page] --> V[Django views]
  V --> P[Pipeline]
  P --> C[Source calls with retries]
  P --> R[Page reading]
  R -.-> M[Model gateway]
  C --> S[Scoring]
  R --> S
  S --> V
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, Django, gunicorn |
| Page | One static HTML file with its script inside |
| Data | Invented merchants in code, no database |
| AI | An optional gateway with a chat completions endpoint |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
git clone https://github.com/MarcBittner/ai-portfolio.git
cd ai-portfolio/projects/merchant-risk-signal-pipeline
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
PYTHONPATH=src python -m riskpipe.evaluate
PYTHONPATH=src gunicorn riskpipe.site:application --bind 127.0.0.1:8080
```

Open http://localhost:8080 in a browser. Set `LLM_GATEWAY_URL` to turn the model on.

## Technical details

- **Retries:** each source call gets up to three attempts with a 4 s limit each. Waits start at 250 ms and double. A rate limited answer sets its own wait.
- **Breaker:** four failures in a row open it for that source. In a batch it then stays open until the run ends.
- **Clock:** source delays and failures are simulated, so their timings repeat. Model time is measured for real and can push a run past the budget.
- **Thresholds:** below 25 is approve, 25 to 59 is review and 60 or more is decline. A sanctions hit declines.
- **Model:** when set and asked, it receives the first 700 characters of the page. The gateway also gets the network address the request reports.
- **Deploy template:** `deploy/fargate.yaml` describes a container service. A test parses it; this project does not show it running.
- **Not included:** real data sources, stored results or a sign in.
