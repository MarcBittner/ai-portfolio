# Catching a bioreactor run going wrong, with rows as evidence

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://bioreactor-run-deviation-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063)](https://docs.pydantic.dev/)

A cell culture in a tank is watched by two systems that label and time things differently. This app
lines them up, flags when readings leave their limits for long enough, and shows rows behind each alert.

**Live demo: [bioreactor-run-deviation-desk.demo.tanglement.ai](https://bioreactor-run-deviation-desk.demo.tanglement.ai)**

All runs and readings are invented.

![A run with its charts and one alert with source rows](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bioreactor-run-deviation-desk/docs/main.webp)

## Try it

1. Run R2041 is open. Its alert shows dissolved oxygen low from hour 90, with the stirrer speed beside each reading.
2. Press **Explain with the model**. The text is marked as written by the model, or by rules, with the reason if a model answer was rejected. A small model can take a while.
3. Press **Approve deviation record**. A numbered record appears with the approver's name and source rows. The name box is already filled in.
4. Open the R2044 run: the pH reading is stuck and is reported as a sensor fault. The R2043 run holds back one lab sample with an unreadable ID.
5. Under **3. Ask the run history**, press the sample questions. The one about antibody titer is turned down. Then press **Run checks**.

## What it does

| Part | What it does |
|---|---|
| Pick a run | Five runs, each with its merged readings and charts |
| Alerts, with their source rows | What went wrong, when it was caught and up to four of its readings |
| Explain with the model | A short explanation for one alert |
| Approve deviation record | Opens a record under the name in the box |
| Ask the run history | Searches the alerts of fourteen runs |
| Checks | Runs the detection rules and the answer checks on test data |

## How the AI is kept honest

- **Rules raise alerts.** Fixed limits and a stuck-reading rule decide, with no model. The limit: the limits are the same for every run and hour, which a real process would not use.
- **A model explanation is checked.** It is replaced if it lists a row it was not shown, cites no row or returns another cause key. Many figures absent from the data are caught too. The limit: the words are not compared with the cause, and some false figures pass, such as one spelled out.
- **The words in your question pick the search.** The model can only agree with them. The limit: the matching is on letter groups, so a question about a growth phase can be read as a pH search.
- **Odd model replies.** Plain prose falls back to the rules. The limit: some oddly shaped replies, such as a list where one word belongs, fail the request.

![A model explanation under an alert](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bioreactor-run-deviation-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  C[Controller feed] --> M[Match IDs, clocks, units] 
  L[Lab feed] --> M
  M --> D[Detection rules] --> A[FastAPI app] --> B[Web page]
  A -->|optional| G[Model gateway] --> V[Checks on the answer] --> A
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its own script and SVG charts |
| Data | Synthetic, generated from a fixed seed and held in memory |
| AI | An optional chat completions gateway, called with the standard library |
| Tests | pytest |

## Run it

Needs Bash and Python 3.11 or later.

```bash
cd projects/bioreactor-run-deviation-desk
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve
```

Then open http://127.0.0.1:8080. To use a model, set `LLM_GATEWAY_URL` to the base address of a gateway that serves `/v1/chat/completions`. The app sends it no key and no model name. Without it, explanations are built by rules.

## Technical details

- **Privacy:** there is no real data. With a gateway set, the alert, its rows and your question go to it, with a random page ID. The approver name is not sent.
- **The data:** hourly controller readings and a lab sample every twelve hours, on a local clock in mg/dL. Finished runs are replayed; nothing is streamed live.
- **Limits used:** temperature 36.5 to 37.5 °C and pH 6.85 to 7.25 for three readings in a row, oxygen under 30% for three, glucose under 1.5 g/L once. Eight identical temperature, pH or oxygen readings in a row count as stuck.
- **Records:** held in server memory under a random page ID, with no login. The name is not verified.
- **Checks:** 40 test runs for each of four faults and for clean runs, plus five checks on the answer guard. The faults were written with the rules, so this catches breakage rather than measuring accuracy.
- **Not included:** no connection to real instruments, no per-recipe limits and no database.
