# Is the new version of the support agent safe to ship?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://llm-trace-eval-poc-kit.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A team changes its AI support agent and needs to know what broke. This app scores sample conversations, groups failures, blocks a risky version
and writes a sheet of success criteria.

**Live demo: [llm-trace-eval-poc-kit.demo.tanglement.ai](https://llm-trace-eval-poc-kit.demo.tanglement.ai)**

The shop, the orders and the conversations are invented.

![Scores per kind of question for two versions of the agent](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/llm-trace-eval-poc-kit/docs/main.webp)

## Try it

1. Press **1. Run eval: baseline vs candidate v2**. A table compares the two versions for each of four kinds of question. Overall the pass rate goes from 80.0% to 90.0%.
2. Press **2. Open a failed case**. You see the question, the answer, each tool call, the judge's reason and the human label. **Ask the LLM judge too** adds a second opinion when a model answers.
3. Press **3. Cluster the regressed candidate's failures**. Version v3's failures fall into named groups. **Add as test case** saves one.
4. Press **4. Gate the regressed candidate**. The page shows BLOCKED and names refunds, down from 0.65 to 0.4.
5. Press **5. Build the POC sheet for candidate v2**. Seven criteria show as met or not met, with a **Download as Markdown** link.

## What it does

| Part of the page | What it shows |
|---|---|
| Traces loaded | The sample set, the judge's agreement with human labels, and a box for your own traces |
| Scores per slice | Pass rate, latency and cost by version; judge flags and tool accuracy for the candidate |
| A failed case | One conversation with its tool calls and both verdicts |
| Failure clusters | Failures grouped by what went wrong |
| Regression gate | Pass or block, with the reason |
| POC success-criteria sheet | Target, measured value and result for seven criteria |

## How the AI is kept honest

- **Code decides, the model comments.** Scores, the gate and the criteria are computed by tested Python. A model only writes the sheet's short summary and a second opinion on one case. The limit: that second opinion changes no score.
- **Some invented figures are caught.** A model summary is dropped for the built-in text when it holds a string of digits found nowhere in the results, the built-in text or the version name (1 is let through). The limit: this is a rough digit match. A known number in the wrong place gets through, and so does a number written as a word.
- **The rule judge is measured against human labels.** On the 240 sample traces its kappa, an agreement score, is 0.759, and the gate blocks below 0.6. It raises 6 false alarms and misses 5 bad answers. The limit: the labels are part of the invented data.
- **A change is judged slice by slice.** v3 loses under 5 points of pass rate overall, yet refunds fall from 65% to 40%, and the gate blocks it. The limit: a slice the new version does not have is skipped.

![A failed refund with its tool calls and the judge's reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/llm-trace-eval-poc-kit/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  D[Invented traces] --> J[Rule judge and tool check]
  U[Your uploaded traces] --> J
  J --> E[Scores and clusters]
  E -->|invented traces only| K[Gate and criteria]
  E --> A[FastAPI app]
  K --> A
  A --> P[One web page]
  A --> S[(SQLite test cases)]
  A -.->|summary, second opinion| G[Optional model gateway]
```

## Stack

| Layer | Used |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Saved test cases | SQLite |
| Scoring | Plain Python |
| Page | One HTML file with its own script |

## Run it

You need Python 3.11 or newer.

```bash
pip install -e ".[dev]"
python -m poc_kit gate --candidate v2     # exit code 0: passes
python -m poc_kit gate --candidate v3     # exit code 1: blocked
python -m poc_kit report --check          # reproduces the stored report
pytest -q
uvicorn poc_kit.api:app --port 8080       # http://127.0.0.1:8080
```

To turn on the model features, set `LLM_GATEWAY_URL` to a chat gateway that takes requests with no model name or key.

## Technical details

- **The judge:** it can flag a number, or a date written like "Dec 12", that it does not find in the question or a tool result. The match is rough, so some invented figures pass. It can also flag "refunded" or "address ... now" when no refund or address call came back without an error; a "declined" result, or a full stop between the words, lets it pass. Other wording gets through: "We issued your refund of five dollars" with no tool call passed.
- **Gate:** blocks when a slice's pass rate drops more than 5 points, overall p95 latency grows more than 25%, or kappa, rounded to three places, is under 0.6.
- **Data:** latencies and token counts are invented, not measured.
- **Privacy:** no sign-in. Saved test cases are seen by each visitor of the same server. Uploaded traces are scored and not stored. With a gateway set, the sheet summary and the second opinion send it the visitor's address; the second opinion also sends a sample case's question, tool results and answer.
- **Limits:** 300 uploaded traces per request; an uploaded answer is cut at 1,000 characters.
