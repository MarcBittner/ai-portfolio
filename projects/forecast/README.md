# Forecast: what comes next in a series of numbers

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://forecast.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)

Someone has sales or traffic numbers and needs the next few values.
This app tries several methods, keeps the one that did best on recent points,
draws a likely range and marks unusual points.

**Live demo: [forecast.demo.tanglement.ai](https://forecast.demo.tanglement.ai)**

The sample series are invented.

![A series with its forecast, range and method](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/forecast/docs/main.webp)

## Try it

1. Open the page. A rising sample series runs on load. Under the chart you see the method picked, its error on held-back points, and the next values.
2. Under **Try this**, press **Seasonal pattern**. The app picks Holt-Winters with a season of four, so the forecast repeats the peaks.
3. Press **Spike anomaly**. The jump to 55 gets an anomaly dot, and the forecast is flat.
4. Type your own numbers in the box, set **method** and **horizon**, and press **Forecast**. You can also load a file with the **CSV** button; the last column is read.

## What it does

| Part | What it does |
|---|---|
| Try this | One-press examples |
| Forecast console | Number box, sample buttons, method, horizon, provider, an **LLM summary** box, CSV and the summary |
| Forecast & anomalies | Chart of history, forecast, range and unusual points, with error scores |
| Settings | Includes theme, routing mode and a model override |
| Help | How to use the app |

## How the AI is kept honest

- **The model does not compute the numbers.** Python code computes the forecast, range, scores and unusual points; the model only writes the summary text. That text is not checked, so it can state a wrong number.
- **The method is picked by a test.** With **method** on auto and at least three values, each candidate forecasts held-back points at the end: a third of the series rounded down, at most eight. The lowest average error wins, and a tie after rounding goes to the earlier candidate. The two seasonal methods join when a season is found or an API caller gives one. On auto, the holdout error shown is the score that chose the method, so it flatters.
- **The range is a simple rule.** On each side of the forecast it is 1.96 times the spread of the gaps between your series and the method's fitted values. It has the same width at the first and last step, so it understates doubt far ahead.
- **Unusual points are judged against the past.** By default, a point is marked when it is three or more standard deviations from the points before it, up to eight of them. A flat stretch blinds the rule: after eight equal whole numbers, even a large jump is not marked.
- **A missing model is not fatal.** When each provider the server tries cannot connect, times out or returns an HTTP error, a template writes the summary. Some malformed replies, such as an empty content list, are not handled and the request fails.

![The forecast repeating a four-point season](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/forecast/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> F[forecast.py: pick method, range, scores]
  F --> M[methods.py]
  F --> P[seasonality.py]
  A --> N[anomaly.py]
  A --> S[llm_summary.py: summary]
  S --> R[llm.py: model providers or template]
  B -. if found .-> O[Ollama on your machine]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Page | One HTML file with inline script and an SVG chart |
| Forecasting | Own code with the standard library: naive, mean, linear trend, SES, Holt, seasonal-naive, Holt-Winters |
| Summary | Ollama, Anthropic, OpenRouter, OpenAI or a gateway address, each optional |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer and bash.

```bash
cd projects/forecast
./run.sh setup
./run.sh test
./run.sh serve   # http://127.0.0.1:8007
```

API pages are at `/docs`.

## Technical details

- **Privacy:** the server has no database and the code does not write your series anywhere. With a model set up and **LLM summary** ticked, the method name, the last eight values, the forecast and the holdout score go to the provider; after a failure the next provider gets them too. The page looks for Ollama on your own machine when it loads, and with **provider** on auto or local it asks that one for the summary.
- **Settings:** saved choices and the theme stay in your browser's local storage. A saved model override is sent with each forecast.
- **Keys:** set `ANTHROPIC_API_KEY`, `OPENAI_API_KEY` or `OPENROUTER_API_KEY` for a hosted model, `OLLAMA_BASE_URL` for an Ollama server at another address, or `LLM_GATEWAY_URL` for a gateway.
- **Limits:** `POST /forecast` takes 2 to 10,000 values and a horizon of 1 to 200. When at least two numbers remain, the page drops other text without saying so, and a trailing comma adds a 0. It inserts the summary as HTML without escaping it.
- **Tests:** 54 pass; 9 that need a running server are skipped.
- **Not included:** login, saved history, ARIMA.
