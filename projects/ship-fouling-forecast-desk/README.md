# Which port will foul the hull, and where to spend the treatment

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ship-fouling-forecast-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![NumPy](https://img.shields.io/badge/NumPy-013243?logo=numpy&logoColor=white)](https://numpy.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

For a team that keeps ship hulls clean with a system that treats them on board. Slime grows fastest while a ship lies still, and how fast depends on the port and the season. This page learns from the test patches of all ships at once, and plans where each ship should spend its limited treatment.

**Live demo: [ship-fouling-forecast-desk-demo.tanglement.dev](https://ship-fouling-forecast-desk-demo.tanglement.dev)**

The ships, the readings and the water data are invented. The port names are real.

![Ports with the days a ship can lie still, and the dose for each stay of three ships](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ship-fouling-forecast-desk/docs/screenshot.png)

## Try it

1. Press **Take the next reading**. One ship finds 64% slime at Santos. The time until barnacles can settle there drops from 2.4 to 1.4 days. Another ship, Borealis, now gets a high dose at Santos and pays for it with less at Durban and Tema.
2. Press **Take the next reading** again. A sensor says 97% at Singapore, where 25 to 76% was likely. The reading is held back and no dose changes. The page says what believing it would have cost: $18,681.
3. Press **Check it with a diver**, then **Read the diver's report**. The text becomes a port, days and a percent. The page says whether a model or fixed rules read it.
4. Press **Use the diver's number**. The sensor was wrong, so its earlier readings stop counting too.
5. Press a dose, for example the one at Santos, to see what each other dose would cost. **Reset sample data** starts over.

## What it does

| Part | What it does |
|---|---|
| How long a ship can lie still | Days at rest until slime covers 20% of a clean, untreated hull, with the range |
| Dose for each stay | The cheapest plan for each voyage, next to one dose everywhere and no treatment |
| Ask a diver | Turns a written report into one reading |
| Readings the forecast has seen | What was expected, what came in, and what was done with it |
| Use your own fleet | Your voyages, prices, lab results, readings and ports |

## How the AI is kept honest

- **One forecast learns from the whole fleet, and it says how sure it is.** It is a Bayesian regression on water temperature, food in the water, port, season and the habit of each sensor. A port without readings gets a wide range. The limit: it knows four seasons for each port, not the weather of the week. Invented readings that fit prove nothing about real water.
- **A strange reading waits for a person.** More than three standard deviations from the forecast, and a sensor reading is held back. A diver's number then decides. The limit: a sensor that drifts slowly can stay inside the range.
- **The plan is computed, not written by a model.** The code tries the allowed doses for the whole voyage against 64 possible oceans that fit the forecast. Tests compare it with a slow search. The limit: dose effect, drag and barnacle risk are assumptions.
- **The language model only reads the diver's text.** The port, the days and the percent must stand in that text. If one does not, or the model fails, fixed rules read it instead. A range such as 40-50% is refused. The limit: both can miss a report in unusual words, and then the page asks for the missing part.

![A reading held back, with what believing it would have cost](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ship-fouling-forecast-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page] -->|whole fleet| A[FastAPI]
  A --> O[ocean.py: forecast and the check on odd readings]
  O --> V[voyage.py: dose plan]
  V --> B
  B -->|diver's text| R[report.py]
  R -->|if LLM_GATEWAY_URL is set| M[Language model]
  M --> C[Check against the text]
  R --> F[Fixed rules]
  C -->|does not fit| F
```

## Stack

| Layer | Choice |
|---|---|
| Forecast and plan | Python 3.11, NumPy |
| Server | FastAPI, Uvicorn, Pydantic, httpx |
| Page | TypeScript, React 19, Vite |
| Tests | pytest and Vitest |
| Container | Docker |

## Run it

Needs Docker.

```bash
cd projects/ship-fouling-forecast-desk
docker build -t ship-fouling-forecast-desk .
docker run -p 8080:8080 ship-fouling-forecast-desk
```

Then open http://localhost:8080. To let a model read the reports, set `LLM_GATEWAY_URL` to an OpenAI-compatible address, and `LLM_MODEL` and `LLM_API_KEY` if it needs them. The tests need Node 22 and Python 3.11:

```bash
cd projects/ship-fouling-forecast-desk
pip install -e ".[dev]"
pytest -q
cd web
npm ci
npm test
```

## Technical details

- **Privacy:** the browser keeps your fleet in its local storage and sends it with each request. The server stores nothing. With a model connected, the diver's text goes to that model.
- **Limits:** 8 ships, 7 stays a voyage, 40 ports and 400 readings. The model is asked at most 200 times a day, then the rules take over.
- **Cost:** extra fuel from drag at sea, plus the risk of barnacles times what they cost. Fuel for the treatment is left out.
- **Season:** the port list shows the month in which the first ship starts. Stays use their own month.
- **Not included:** sign-in, live ship positions, real ocean data and control of the hardware.
