# Retail client report sign-off desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://retail-report-signoff-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)

An agency reports retail results to client brands, and one file counted twice or one loosely
defined metric costs trust. This desk compares each figure on a weekly report with the
retailer's own total, names a likely cause when one is off, and releases the report to the
client view after a sign-off.

**Live demo: [retail-report-signoff-desk.demo.tanglement.ai](https://retail-report-signoff-desk.demo.tanglement.ai)**

The client brands and all figures are invented.

![A client report blocked because one sales figure differs from the retailer total](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/retail-report-signoff-desk/docs/main.webp)

## Try it

1. Press **Reset data**, then **Run tie-out checks** for Northfield Snacks. One sales figure reads **off**: the tile sums ordered sales, not shipped sales.
2. Press **Use certified datasets**, then **Run tie-out checks** again. The report reads `staged`.
3. Press **Draft from certified figures**, add the sentence "Sales rose 40%." to the end of the summary and press **Sign off**. It is refused because the person who built the report is selected. Choose Sam in **Reviewer** and press **Sign off** again. Now 40% is named as a number that is not on the report.
4. Delete that sentence, press **Sign off**, then **Publish to client**. The **Client view** tab shows the report with the reviewer's name.
5. Open **Build roadmap**, set **Growth goal** to **Win work** and press **Build the plan**. It shows an order of builds with cost, yearly worth and payback, and a short investment case.

## What it does

| Part | What it does |
|---|---|
| Client reports | Six figures per brand, the checks, the written summary, sign-off, publishing and a release log |
| Client view | Published reports with the reviewer's name |
| Data glossary | The definition, owner and certified query for both metrics |
| Build roadmap | Ranks data builds from invented estimates, keeping each build after the ones it needs |

## How the AI is kept honest

- **A model only drafts the summary.** It is asked to rewrite a summary that code made from the figures. With no gateway set, a refused connection or an answer from the gateway's offline tier, that template text is used.
- **Code checks the summary at sign-off.** It reads figures written like $38,279 and 8.4%. A dollar figure must match a figure on the report, or one metric summed across retailers, to the precision written, and a percentage an ad cost ratio. The limit: a right number beside the wrong retailer passes, and other forms, such as words, billions, a minus sign or a comma inside a percentage, are misread or missed.
- **A figure must be within 0.1% of the retailer's total.** The total comes from a separate control table, not from the loaded rows.
- **A saved change drops a sign-off.** Repointing the tiles or saving new summary text takes the report out of the client view. The limit: **Publish to client** does not save text typed after sign-off.
- **The builder cannot sign.** The server refuses that name. The limit: there is no sign-in, so anyone can pick a reviewer.

![The client view showing a published report with the reviewer's name](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/retail-report-signoff-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[One page in the browser] --> A[FastAPI app]
  A --> E[engine.py: checks, sign-off, publish]
  A --> L[llm.py: optional gateway]
  A --> R[roadmap.py: build order]
  E --> D[(DuckDB in memory)]
  W[warehouse.py: invented loads] --> D
  E --> M[metrics.py: glossary and queries]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Data | DuckDB in memory, standing in for a cloud warehouse |
| Model | Optional, through a chat completions endpoint |
| Page | One HTML file with its own inline script |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer and a clone of this repository.

```bash
cd projects/retail-report-signoff-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn signoff.api:app --port 8080
```

Then open port 8080. Set `LLM_GATEWAY_URL` to have a model draft the summary.

## Technical details

- **Data:** one week for four brands across Amazon, Target and Walmart, as raw load tables with certified views that keep the newest row.
- **Seeded faults:** a tile on the wrong definition for Northfield Snacks, a file sent twice for Harbor Pet Co and a late feed for Brightleaf Home, which **Reload late feed** fills.
- **State:** shared by everyone on the page. **Reset data** or a restart clears it.
- **API:** described at `/docs`.
- **Not included:** sign-in, real retailer connections, scheduled loads.
