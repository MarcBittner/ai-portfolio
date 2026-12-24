# Storage Release Signoff

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://bess-release-signoff-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License](https://img.shields.io/badge/license-proprietary-lightgrey)](LICENSE)
![Python](https://img.shields.io/badge/Python-3.11-3776ab)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688)
![Model](https://img.shields.io/badge/model-shared%20gateway-6b4fbb)

For the engineer who has to sign off a battery storage and microgrid design before it is quoted or built. The app traces each customer need to a requirement and a test result, rebuilds the promised availability from the block diagram, and answers yes or no with the reasons.

**Live demo: https://bess-release-signoff-demo.tanglement.dev**

The sites, requirements, results and failure figures are invented.

![The data hall site held for both releases, with the availability model below](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bess-release-signoff/docs/main.webp)

## Try it

1. Open the page. **Data hall, 20 MW critical load** is selected. Both cards, **Release for quotation** and **Release for construction**, read NO, and availability reads 84.485% against a 99.9% guarantee.
2. In **Availability model**, set **PCS** installed to 7 and its **Spare on site** to yes, then set **XFR** spare to yes. Availability rises to 99.927%. Both cards still read NO, because requirement R1 failed its test.
3. Under **Written decision**, press **Write the memo**, then **Try a memo that says yes to everything**. The second one is rejected, with the reason.
4. Type a name in **Your name** and press **Sign the release**. It is refused while items are open. **Record a hold** records the open items and an evidence hash.
5. Under **New customer need to requirement**, press **Sample need 1** and **Draft requirement**. Then try **Sample need 3**, which states no limit and gets no requirement.

## Screens

The app is one page.

| Part | What it does |
|---|---|
| Site | Switches between a data hall, a hospital campus and a factory |
| Verdict cards | Yes or no for quotation and for construction, with each open item |
| Availability model | Blocks, units needed and installed, spare, evidence, hours down a year |
| Requirement traceability | Need, requirement, verification method, result and status |
| Failure modes | Severity, occurrence, detection, risk number and whether the fix is verified |
| Written decision | The memo, a signature or a hold |
| New customer need | Drafts a requirement from a sentence |

## How the AI is kept honest

- **The verdict is computed by code.** The model is asked to write the memo, and its answer does not change the yes or no. The limit: the verdict is only as good as the figures entered for the site.
- **A memo is checked before it is shown.** It has to open with the computed verdict, name the open items, and add no number or reference. The limit: these are text checks, so a memo can pass and still be badly worded.
- **A drafted requirement keeps the customer's limit.** The draft must say "shall" and carry that number and unit. The limit: it reads one limit per need.
- **Guarantees rest on held evidence.** A block known only from a supplier datasheet counts at half its stated time between failures. The limit: the factor of one half is a chosen rule, not a measurement.
- **The page says who wrote the text.** When the model is silent or its draft is rejected, rules write it and the page says so.

![The written decision, with a model memo rejected and the rule-written one shown](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bess-release-signoff/docs/memo.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI]
  A --> E[Engine: availability, trace, verdicts]
  A --> W[Writer: memo and requirement checks]
  W --> G[Shared model gateway]
  W --> R[Rule-written fallback]
  E --> D[(Invented site data in code)]
```

## Stack

| Layer | Choice |
|---|---|
| Service | Python 3.11, FastAPI, Pydantic |
| Page | One HTML file with plain JavaScript |
| Model | A shared gateway over HTTP, optional |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or newer.

```bash
pip install -e '.[dev]'
pytest -q
PYTHONPATH=src uvicorn signoff.api:app --port 8080
# optional: export LLM_GATEWAY_URL=https://your-gateway before starting
```

## Technical details

- **Availability:** each unit is time between failures over that plus repair time. Without a spare on site, the supplier lead time is added to repair. A block needs k of n units, and blocks are in series. Failures are treated as independent.
- **Releases:** quotation needs the package list, no failed or missing requirement and the guarantee met. Construction also needs each result run, no datasheet-only block and no unverified failure mode of severity 8 or higher.
- **Privacy:** changes and signatures stay in the request and the page. The server stores no visitor state.
- **Limits:** no power flow, protection study or standards text is modelled. The signature is a record on screen, not an electronic signature.
- **Tests:** the k of n formula is checked against a full enumeration, and the verdicts, memo rejections and draft checks have their own cases.
