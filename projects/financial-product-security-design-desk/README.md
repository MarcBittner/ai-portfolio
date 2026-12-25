# Financial Product Security Design Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://financial-product-security-design-desk-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A bank wants to launch a product. Security controls stop fraud, but some of them also drive
customers away and take time to build. This demo puts those costs side by side and writes a
decision record for the recommended option.

**Live demo: [financial-product-security-design-desk-demo.tanglement.ai](https://financial-product-security-design-desk-demo.tanglement.ai)**

The bank, its products and all the figures are invented.

![Three control options costed per year, with the recommended one highlighted](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/financial-product-security-design-desk/docs/main.webp)

## Try it

1. Open the page. Under **Initiative** you see **Instant payout to a debit card**. The risk-based option is recommended at $666,476 a year. The checklist option is too slow for the window.
2. Move **Launch window** to 8 weeks. The checklist option now fits, but still costs more, at $775,909.
3. Move **Fraud vs plan** to 2x. The recommendation changes to **Everything the control checklist lists**.
4. Choose **Raise mobile check deposit limit from $5,000 to $10,000** in **Initiative**. The window resets for that product and fraud stays at 2x.
5. Read the **Decision record** at the bottom and press **Copy** to take it with you.

## What it does

| Part | What it does |
|---|---|
| What the business is trying to do | Shows the owner, revenue model, acceptable loss, regulatory intent and questions to settle |
| The customer journey and where it can be attacked | Lists threats at each step and the controls of the recommended option |
| Options, costed per year | Compares expected loss, lost customers, run cost and build weeks |
| What would change the recommendation | Reruns the choice at several fraud levels |
| Decision record | Writes the decision, or says that no option fits the window |

## Why it is built this way

- **The recommendation is the cheapest option that fits the window.** Its yearly cost is expected loss plus lost customers plus run cost. The acceptable loss figure is shown but does not drive the choice.
- **Lost customers are priced next to fraud loss.** For each control, code multiplies the share of sessions it touches, the share that give up and the revenue. The shares are assumptions, and adding controls up can count a customer twice.
- **Build time assumes two parallel streams.** It is the longest control, or half the total rounded up if that is more. It ignores dependencies between controls.
- **The choice is rerun at other fraud levels.** The table covers 0.5x, 1x, 2x, 3x and 4x, using your volume and window. Levels between those are not shown.

![The fraud level table and the decision record](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/financial-product-security-design-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  D[Initiative data] --> M[Cost model]
  A --> M
  M --> O[Options and recommendation]
  M --> S[Fraud level table]
  M --> R[Decision record]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with its script inline |
| Data | Sample initiatives written in one Python file |
| Tests | pytest |
| Container | Dockerfile that runs as a non-root user |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/financial-product-security-design-desk
pip install -e ".[dev]"
pytest -q
uvicorn designdesk.api:app --port 8080
```

## Technical details

- **No model:** the numbers come from the cost model, so the same inputs give the same results.
- **Expected loss:** for each threat, volume times an assumed exposure rate times the fraud level, reduced by the assumed effect of each control in the option.
- **Changing things:** the sliders set volume, fraud and launch window. New products and controls mean editing the data file.
- **Known limit:** when nothing fits the window, the record's revisit note still says the recommendation holds.
- **Privacy:** the page sends the chosen initiative and slider values to the app. The app code does not store them.
- **Not included:** sign-in, saved decisions, measured fraud data and legal advice. The regulatory notes are short summaries written for the demo.
- **App endpoints:** `GET /`, `/health`, `/api/initiatives` and `POST /api/analyze`. API docs are at `/docs`.
