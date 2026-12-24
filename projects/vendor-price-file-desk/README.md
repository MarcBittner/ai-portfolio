# Vendor Price File Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://vendor-price-file-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Django](https://img.shields.io/badge/Django-092E20?logo=django&logoColor=white)](https://www.djangoproject.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A furniture store gets a new price list from each manufacturer every month, and the list keeps
changing shape. This app finds what changed in its meaning, shows what each reading would do to
the store's prices, and loads only the rows that make sense.

**Live demo: [vendor-price-file-desk-demo.tanglement.dev](https://vendor-price-file-desk-demo.tanglement.dev)**

The vendors, products, prices and sales are invented.

![A rug price list with a missing cost column and two columns that could replace it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/vendor-price-file-desk/docs/screenshot.png)

## Try it

1. **Rugs, October** says **Do not load this file yet**. The old cost column is gone. Press **Use Stocking Dealer**: 82 prices would fall, and the page says how much 30 days of sales would lose. Press **Change**, then **Use Drop Ship**. It repeats last month's cost to the cent in 22 rows.
2. Press **Confirm carton reading**. Runners are now priced per carton of 2. Mats come in cartons of 6 but are still priced each.
3. Press the button that starts with **Stop selling**. The email ends two collections. The other missing rugs stay on sale.
4. Under **Row by row**, press `HAL-3505`. A digit is missing from its cost. Type `589.84` in **Right cost of one** and press **Use this cost**.
5. Press the button that starts with **Load**, then **Check the November file**. It asks nothing: the saved answers were tested on it and fit. **Undo this load**, back on the October file, restores the old prices.

## What it does

| Part | What it does |
|---|---|
| Questions about this file | Asks what the rows leave open, with the evidence and the cost of a wrong answer |
| Row by row | Shows each change, each held row with its reason, and the price worked out step by step |
| Limits | Sets how far a cost may move and how little margin a price may leave |
| Questions for the vendor | Writes one message from the held and missing rows |
| Check your own file | Reads your .csv, .xlsx or pasted rows against the sample catalogue |

## How the AI is kept honest

- **Code does the numbers.** Columns, cartons and prices are worked out by fixed rules. A model, where one is set, only reads the vendor's email. They need SKUs the store knows.
- **A claim needs its sentence.** Code throws out a discontinued collection unless the quoted sentence is in the email, names that collection and plainly says it ends. "Back-ordered, not discontinued" does not pass. The check looks for set words, so unusual wording is missed and those rugs stay on sale.
- **The page says who read the email.** Without a model, or when it fails, fixed rules read it and a label says so. The label is no proof, so the quoted sentence stands beside it.
- **A person decides.** Nothing is loaded while a question is open. The server checks this again, not only the page. The app does not record who decided.

![The answered file, ready to load, and one repaired cost with its price worked out step by step](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/vendor-price-file-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page] -->|rows and answers| N[Django Ninja API]
  N --> E[Rules in engine.py]
  N --> S[store.py, one transaction per load]
  S --> D[(PostgreSQL)]
  N -->|email text| M[Language model, optional]
  M -->|claims with quotes| C[Check against the email]
  C --> E
```

## Stack

| Layer | Choice |
|---|---|
| API | Python 3.11, Django, Django Ninja, Pydantic |
| Data | PostgreSQL, with set-based SQL for the load and the undo |
| Page | TypeScript, React, Vite |
| Files | openpyxl for workbooks |
| Tests | pytest against a real PostgreSQL, Vitest for the page |

## Run it

Needs Docker. The image carries its own PostgreSQL.

```bash
docker build -t vendor-price-file-desk .
docker run -p 8080:8080 vendor-price-file-desk
```

Then open `http://localhost:8080`. For the tests, set `DATABASE_URL` to a PostgreSQL server you can write to:

```bash
pip install -e ".[dev]"
pytest -q
```

## Technical details

- **How a cost column is found:** costs that did not move identify a column better than a small average change. The saved column is tested the same way, in case a header keeps its name but changes its meaning.
- **SKUs:** a spreadsheet turns `0043427` into `43427` and `20E03` into `2.00E+04`. The app repairs these when one SKU fits and holds the row when two do. A SKU listed twice with different costs, cartons or MAPs is held too.
- **Loads:** a load locks the vendor, checks the version the page was built from, and writes prices and history together. An old page gets a 409. A double press loads once.
- **Privacy:** the server does not store an uploaded file or an email. A set model gets the email.
- **Settings:** `LLM_GATEWAY_URL` is an OpenAI-compatible address. `LLM_MODEL` and `LLM_API_KEY` are optional.
- **Data:** each browser has its own copy of the store. The 60 latest are kept, and a restart starts them afresh.
- **Limits:** 5,000 rows, 40 columns and 3 MB a file. MAP is read as the price of one. Lost sales use last month's sales.
- **Not included:** sign-in, prices that start on a later date, stock levels, new product records, and fetching files by SFTP.
