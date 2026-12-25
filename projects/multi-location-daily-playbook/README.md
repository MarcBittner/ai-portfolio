# Tomorrow's plan for a group of restaurants

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://multi-location-daily-playbook.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A restaurant group's systems record what happened yesterday, but a manager has to decide
about tomorrow. This app forecasts guests for each location, suggests labor hours and orders,
finds supplier overcharges, and prices accepted decisions once the day is over.

**Live demo: [multi-location-daily-playbook.demo.tanglement.ai](https://multi-location-daily-playbook.demo.tanglement.ai)**

All locations, sales, suppliers and prices are invented.

![Tomorrow's forecast and staffing for each location](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/multi-location-daily-playbook/docs/main.webp)

## Try it

1. Read the first table. It shows expected guests, the events behind them and a staffing suggestion, with a backtest against "same as last week" below.
2. Press **Write the brief**. A few sentences appear, with a label under them.
3. Press **Scan without second pass**. Two look-alike invoice lines are marked as dropped, with the reason. **Scan with second pass** lists the real ones.
4. Press **Accept all**, then **Close the day**. Staffing and orders are priced against the actual guests, including a labor cut that went too deep, and disputes count the overcharge.
5. Press **Show the audit chain** to see the decisions, each with a hash.

## What it does

| Part of the page | What it does |
|---|---|
| How busy will tomorrow be? | Forecast and labor hours for each location, and one backtest |
| A morning brief | Short text for the chosen location |
| Which vendor invoices overcharged you? | Rule scan, then a check against contract changes, credits and deliveries |
| Decide, then see what each decision earned | Accept or decline, then close the day |
| Eval and audit | Built-in checks and the hash-chained log |

## How the AI is kept honest

A model is optional and words the brief. Code does the forecast, the arithmetic and the invoice audit.

- **The forecast is plain code.** Labor hours and orders follow from it by arithmetic, without the model. The limit: the figures rest on invented history and a listed events calendar.
- **A brief naming another location is rejected.** The check looks for the first word of each other location's name. The limit: another short form of a name passes, and so does a reply marked offline.
- **The second pass reads the evidence.** A price covered by a later schedule, or a shortage covered by a credit memo, is dropped. The limit: it knows the evidence kinds written in `invoices.py`.

![The invoice scan with look-alikes dropped](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/multi-location-daily-playbook/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  H[Sales history and events] --> F[Forecast] --> P[Labor and orders]
  I[Invoices] --> S[Rule scan] --> V[Second pass]
  P --> D[Decisions]
  V --> D --> C[Close the day] --> L[Priced ledger]
  F --> T[Template facts]
  P --> T
  V --> T --> M[Optional model] --> K[Brief check]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its own script |
| Model | Optional, through a chat completions gateway set by `LLM_GATEWAY_URL` |
| Data | Python code and memory |
| Tests | pytest and a built-in eval |

## Run it

Needs Python 3.11 or newer. No key is needed. The last command starts the server at http://127.0.0.1:8074.

```bash
cd projects/multi-location-daily-playbook
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve
```

## Technical details

- **Forecast:** recent same weekdays with past event effects divided out, a capped one-week trend, then tomorrow's listed events.
- **Labor:** hours are cut or added only outside a band around the schedule.
- **Money:** a cut that leaves the shop short is charged at three times the wage for the missing hours. That factor is an assumption of the demo, not a measurement.
- **State:** decisions and logs are held in memory.
- **Data:** fixed invented data, including what really happens tomorrow, for the replay.
- **Tests:** the eval checks the forecast, the invoice scan and the brief check against this invented data.
- **Not included:** no sign-in, and no till, scheduling or supplier system is connected.
