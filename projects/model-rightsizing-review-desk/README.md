# Model Right-Sizing Review Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://model-rightsizing-review-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SciPy](https://img.shields.io/badge/SciPy-8CAAE6?logo=scipy&logoColor=white)](https://scipy.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A bank's AI teams ask for more than twice the GPUs that exist. Serving a smaller version of a model would free
some, but the smaller version is not the one that was tested. For whoever runs AI engineering, this desk works out
what each product needs, drops each saving its tests do not support, and picks the cheapest plan that fits.

**Live demo: [model-rightsizing-review-desk-demo.tanglement.dev](https://model-rightsizing-review-desk-demo.tanglement.dev)**

All products, models, test results and prices are invented.

![Eight products ask for 126 GPUs, three plans side by side, and the advice for each product](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/model-rightsizing-review-desk/docs/screenshot.png)

## Try it

1. Press **Shrink everything**. It fits in 37 of 48 H100, but 2 products fail a test, 2 are not proven and 4 are not reviewed.
2. Open **Card dispute assistant**. The 4-bit setup holds on all cases together, yet answers in Spanish fall from 90.0% to 82.9%.
3. Press **Hold** on the 8-bit setup on your own GPUs. The weekly cost rises from $37,544 to $40,316, and the note names the products that move.
4. Go back with **All products** and raise **Review hours** from 72 to 96. **Loan document reader** starts and the weekly cost falls to $20,088.
5. Press **Paste a request**, **Read request**, then **Add to the review**. The team asked for 12 GPUs, its own numbers need 4, and it waits because nothing is tested.

## Screens

| Screen | What it does |
|---|---|
| All products | Three plans, the limits and what more of each is worth, the advice per product, and the tests worth running next |
| Product | Every setup, its effect on the others, its proof by customer group, the GPU arithmetic, and forms for test results and sign-offs |
| Paste a request | Copies the sizing numbers out of a team's message, each with the words it came from |
| Decision record | The decisions, the test numbers behind each, open reviews and blocked setups, as text to copy or download |

## How the AI is kept honest

- **A test counts only for what was tested.** Results belong to one model, number format and context length. A setup without its own result stays out of the plan, and so does one with too few cases. The desk trusts the counts you enter.
- **The average does not hide a group you test.** Each group is compared with the reference setup. The worst plausible drop must stay inside the margin (95%, one-sided, Newcombe's method). The answer is "holds", "worse" or "cannot tell", with the number of extra cases needed. A group nobody tested stays unseen.
- **The plan is the cheapest of the setups listed.** Integer programming picks one choice per product within GPUs, review hours and spend. The tests compare six changed reviews with every combination. If the solver runs out of time, no plan is shown.
- **The reading model is checked, for wrong numbers only.** A number from a pasted request is kept only if its quote is in the message and the quote says that number. It can still put a number in the wrong field, so the quote is shown. Without a model, or when it fails, plain rules read the message, and the screen says which one did.

![The proof for one setup, by customer group](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/model-rightsizing-review-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser, holds the review file] -->|whole review| A[FastAPI]
  A --> C[Checks the file]
  C --> G[GPU count per setup]
  C --> E[Proof and review hours]
  G --> P[Planner, SciPy milp]
  E --> P
  P --> R[Plan, reasons, decision record]
  A -->|pasted request| M[Model or plain rules]
  M --> Q[Quote check]
```

## Stack

| Layer | Choice |
|---|---|
| Back end | Python 3.11, FastAPI, Pydantic |
| Planner | SciPy `milp` |
| Front end | React 18, TypeScript, Vite |
| Model | Optional: an address in `LLM_GATEWAY_URL` that answers `/v1/chat/completions`; no key is sent |
| Tests | pytest, Vitest, Ruff |

## Run it

Needs Docker.

```bash
docker build -t model-rightsizing-review-desk .
docker run -p 8080:8080 model-rightsizing-review-desk
# optional: -e LLM_GATEWAY_URL=https://your-gateway -e LLM_MODEL=your-model
```

Open `http://localhost:8080`.

## Technical details

- **Privacy:** the review is kept in the visitor's browser and sent with each request. The server stores nothing, so two visitors do not mix and a restart keeps the review. A pasted request goes to the model address when one is set.
- **Your own data:** **Save file** and **Open file** move the whole review as JSON. It includes GPU types, load tests, margins and review hours. The limit is 20 products and 400 KB.
- **GPU count:** calculated from weights, memory per request, one measured load test and both speed limits at 70% load. Tier 1 products get one spare replica. It is an estimate. In a simulated server, 36 of 40 random products kept both limits, so a load test still has the last word.
- **Cost:** rented GPUs, outside models and the weekly value of launches that wait. GPUs already reserved count as paid, and so does an extra node.
- **Tests:** hand-worked cases for the count, proof and plan, plus the simulation, request reader and API.
- **Not included:** sign-in, live GPU metrics, placing replicas on single nodes, and staff effort to move a product.
