# Carbon footprint from a messy parts list

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://bom-carbon-footprint-agent.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A buyer of electronics asks for the carbon footprint of a product, and the parts list is free
text with weights missing. This demo matches each line to an emission factor and chases the
missing weights.

**Live demo: [bom-carbon-footprint-agent.demo.tanglement.ai](https://bom-carbon-footprint-agent.demo.tanglement.ai)**

The parts list, suppliers and emission factors are made up. Do not report these figures.

![The footprint total and the mapped parts list](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bom-carbon-footprint-agent/docs/main.webp)

## Try it

1. Press **1. Analyze the sample BOM**. A total appears over the lines that have a weight, with a confidence for each line.
2. Press **2. Chase missing supplier data**. One weight is accepted, one is rejected and one supplier never replies.
3. Press **3. Inspect the ambiguous line**. Two capacitor types tie. Pick one and press **Override**.
4. Press **4. Inject a wrong model answer**. The page flags a wrong total and a line that does not exist.
5. Press **5. Ask it to certify carbon neutral**, then open the **Eval** tab.

## Screens

| Screen | What it shows |
|---|---|
| Workbench | Total, summary, parts list, match explanation, supplier steps and a question box |
| Eval | Match scores on two labelled sets, the figure check and a pass or fail gate |
| Audit log | Analyses, supplier chases, overrides, resets and refused questions, chained by hash |

## How the AI is kept honest

- **Plain code computes the footprint.** It multiplies quantity, weight and factor. The limit: an estimated weight counts in the total, and a line with no weight is left out.
- **A model pick must come from that line's options.** The model is sent the lines the rules flag, and its picks stay flagged for review. The limit: a line with no keyword match is offered the whole factor table, and a reply can also change a line that was not sent.
- **Some claim requests are refused by pattern.** "Carbon neutral" and "net zero" are on the list. The limit: "Is it carbon free?" does not match.

![A wrong model answer flagged](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bom-carbon-footprint-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  L[Sample parts list] --> R[Keyword rules] --> C[Arithmetic] --> S[Summary] --> V[Figure check] --> P[Browser page]
  R -. flagged lines .-> G[Model gateway]
  S -. wording .-> G
  A -. request drafts .-> G
  A[Supplier chaser] --> D[(SQLite in memory)] --> C
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Store | SQLite in memory unless `DB_PATH` is set |
| Screen | One static HTML page |
| Model | Offline rules by default; a chat completions gateway when chosen, if `LLM_GATEWAY_URL` is set |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/bom-carbon-footprint-agent
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m bomcarbon.evaluate
uvicorn bomcarbon.api:app --port 8080
```

Then open http://127.0.0.1:8080.

## Technical details

- **Supplier chaser:** code asks for each missing weight up to two times. A missing answer, or one outside the range for the keyword rules' factor, becomes that factor's default weight, marked as an estimate. An override does not change that range. The suppliers are simulated.
- **Evaluation:** 52 lines written with the rules score 1.0. On 16 other lines accuracy is 0.5625, and the misses are flagged for review.
- **Privacy:** there is no sign-in. With the free model chosen, line text, figures, supplier names and a visitor address taken from the request go to the gateway. The question box does not call it.
- **State:** overrides and weights are kept by a session id from your browser. A restart clears them by default.
- **Audit log:** changing an entry's time, action or detail without redoing its hash breaks the chain. The hash has no secret key, and removing the newest entries is not detected.
- **Not included:** uploading your own parts list, real emission factors or a reporting method.
